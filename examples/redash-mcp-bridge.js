#!/usr/bin/env node
/**
 * Redash MCP stdio Bridge
 *
 * CodeBuddy <--stdio--> 本脚本 <--HTTP+Mcp-Session-Id--> Redash MCP
 *
 * 解决 CodeBuddy 客户端不会在后续请求中带上 Mcp-Session-Id 的问题。
 * 本脚本自动处理 initialize 响应里返回的 session id，并在之后所有请求里自动带上。
 */

const http = require('http');
const https = require('https');
const { URL } = require('url');
const readline = require('readline');

// ====== 配置区 ======
const MCP_URL = process.env.REDASH_MCP_URL || '';
const REDASH_EMAIL = process.env.REDASH_EMAIL || '';
const REDASH_PASSWORD = process.env.REDASH_PASSWORD || '';
const REDASH_API_KEY = process.env.REDASH_API_KEY || '';

if (!MCP_URL) {
  throw new Error('REDASH_MCP_URL is required, e.g. http://localhost:8000/mcp');
}

// 屏蔽一切代理环境变量（避免被讯飞内网代理拦截）
delete process.env.HTTP_PROXY;
delete process.env.HTTPS_PROXY;
delete process.env.http_proxy;
delete process.env.https_proxy;
delete process.env.ALL_PROXY;
delete process.env.all_proxy;

// ====== 状态：会话 id ======
let sessionId = null;
// 缓存客户端 initialize 参数，用于上游会话失效后自动重新握手
let clientInitParams = null;
let reinitPromise = null;

const isSessionInvalid = (err) => {
  if (!err || !err.message) return false;
  // Upstream/proxy variants may return JSON, plain text, or only the status.
  return /(?:HTTP|upstream HTTP) 404\b/i.test(err.message)
    && /session\s*(?:not found|expired|invalid)|unknown session/i.test(err.message);
};

const targetUrl = new URL(MCP_URL);
const isHttps = targetUrl.protocol === 'https:';
const httpModule = isHttps ? https : http;

function log(...args) {
  // 所有日志打到 stderr，别污染 stdout（stdout 是 MCP JSON-RPC 通道）
  console.error('[redash-bridge]', ...args);
}

/**
 * 把 MCP JSON-RPC 请求以 HTTP POST 发给上游 Redash MCP
 * 正确处理：
 * 1. initialize 响应头里的 Mcp-Session-Id，记录下来
 * 2. SSE 风格响应（event: message \n data: {...}），解析出 data 行的 JSON
 * 3. 纯 JSON 响应
 */
function forwardToRedash(rpcPayload, opts = {}) {
  return new Promise((resolve, reject) => {
    const body = JSON.stringify(rpcPayload);
    const headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json, text/event-stream',
      'Content-Length': Buffer.byteLength(body),
      ...(REDASH_API_KEY
        ? { 'X-Redash-Api-Key': REDASH_API_KEY }
        : { 'X-Redash-Email': REDASH_EMAIL, 'X-Redash-Password': REDASH_PASSWORD }),
    };
    if (sessionId && !opts.noSession) headers['Mcp-Session-Id'] = sessionId;

    const req = httpModule.request(
      {
        hostname: targetUrl.hostname,
        port: targetUrl.port || (isHttps ? 443 : 80),
        path: targetUrl.pathname + (targetUrl.search || ''),
        method: 'POST',
        headers,
      },
      (res) => {
        // 服务端可能在响应头里给新的 session id（通常只在 initialize 里）
        const newSid =
          res.headers['mcp-session-id'] || res.headers['Mcp-Session-Id'];
        if (newSid && newSid !== sessionId) {
          sessionId = newSid;
          log('session id established:', sessionId);
        }

        let raw = '';
        res.on('data', (chunk) => (raw += chunk));
        res.on('end', () => {
          if (res.statusCode !== 200 && res.statusCode !== 202) {
            return reject(
              new Error(
                `upstream HTTP ${res.statusCode}: ${raw.slice(0, 500)}`,
              ),
            );
          }

          // notifications 类请求上游可能返回 202 + 空 body
          if (!raw || !raw.trim()) return resolve(null);

          // 可能是 SSE 风格：event: message\ndata: {...}
          // 也可能是纯 JSON
          const trimmed = raw.trim();
          if (trimmed.startsWith('{')) {
            try {
              return resolve(JSON.parse(trimmed));
            } catch (e) {
              return reject(new Error('bad JSON: ' + trimmed.slice(0, 200)));
            }
          }

          // SSE 解析：找到 data: 开头的行
          const dataLine = raw
            .split(/\r?\n/)
            .find((line) => line.startsWith('data:'));
          if (!dataLine) {
            return reject(new Error('no data line in SSE: ' + raw.slice(0, 200)));
          }
          const jsonStr = dataLine.slice(5).trim();
          try {
            resolve(JSON.parse(jsonStr));
          } catch (e) {
            reject(new Error('bad SSE data JSON: ' + jsonStr.slice(0, 200)));
          }
        });
      },
    );
    req.on('error', reject);
    req.write(body);
    req.end();
  });
}

// ====== 会话恢复 ======
// 上游 MCP 重启后旧 session 会失效（HTTP 404 Session not found）。
// 此时清空 sessionId，用客户端原始 initialize 参数重新握手，再重试原请求一次。
async function reinitializeUpstream() {
  if (reinitPromise) return reinitPromise;
  reinitPromise = (async () => {
    log('upstream session invalid, re-initializing...');
    sessionId = null;
    const params = clientInitParams || {
      protocolVersion: '2024-11-05',
      capabilities: {},
      clientInfo: { name: 'redash-bridge', version: '1.1.0' },
    };
    const initResp = await forwardToRedash(
      { jsonrpc: '2.0', id: 'bridge-reinit-' + Date.now(), method: 'initialize', params },
      { noSession: true },
    );
    if (!sessionId) {
      throw new Error('re-initialize failed: no Mcp-Session-Id returned');
    }
    try {
      await forwardToRedash(
        { jsonrpc: '2.0', method: 'notifications/initialized' },
        { noSession: false },
      );
    } catch (e) {
      log('initialized notification failed (ignored):', e.message);
    }
    log('re-initialized, new session:', sessionId);
    return initResp;
  })().finally(() => {
    reinitPromise = null;
  });
  return reinitPromise;
}

// ====== stdio 主循环 ======
// CodeBuddy 通过 stdin 按行发 JSON-RPC，我们按行把响应写到 stdout
const rl = readline.createInterface({ input: process.stdin });

rl.on('line', async (line) => {
  line = line.trim();
  if (!line) return;

  let req;
  try {
    req = JSON.parse(line);
  } catch (e) {
    log('bad JSON from client:', line.slice(0, 200));
    return;
  }

  // 记录客户端 initialize 参数，供上游重启后重新握手复用
  if (req && req.method === 'initialize' && req.params) {
    clientInitParams = req.params;
  }

  try {
    let resp;
    try {
      resp = await forwardToRedash(req);
    } catch (err) {
      if (!isSessionInvalid(err)) throw err;
      await reinitializeUpstream();
      resp = await forwardToRedash(req);
    }

    // notifications（无 id）或 202 空响应：不需要回
    if (resp == null) return;

    process.stdout.write(JSON.stringify(resp) + '\n');
  } catch (err) {
    log('forward error:', err.message);
    // 如果客户端请求有 id，才需要回错误（notifications 不回）
    if (req && req.id != null) {
      process.stdout.write(
        JSON.stringify({
          jsonrpc: '2.0',
          id: req.id,
          error: { code: -32603, message: err.message },
        }) + '\n',
      );
    }
  }
});

rl.on('close', () => {
  log('stdin closed, exit');
  process.exit(0);
});

process.on('SIGINT', () => process.exit(0));
process.on('SIGTERM', () => process.exit(0));

log('redash-mcp stdio bridge started, upstream:', MCP_URL);
