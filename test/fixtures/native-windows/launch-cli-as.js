#!/usr/bin/env node
/**
 * Start the installer's CLI as if Node ran on the platform a test names, with
 * the npm registry's answer served by the test.
 *
 * Usage: node launch-cli-as.js <platform> <latest-version> <requests-file> <cli> [argument ...]
 *
 * <platform> is the value `process.platform` takes (`win32`, `linux`,
 * `darwin`), or `-` to leave Node's own. The launcher defines it before it
 * loads anything of the installer, then loads <cli> (`tools/cli/ucg-cli.js`
 * or a copy of it) as Node runs a script it is given, with `process.argv` set
 * to the CLI and its arguments. `os.platform()` reads the same value.
 *
 * No request leaves the process: `https.get`, `https.request`, `http.get` and
 * `http.request` answer every request with status 200 and
 * `{"version":"<latest-version>"}`, the shape of the registry's answer for a
 * package's latest version, and append the request's address to
 * <requests-file>, one line each, so a test can tell whether a version check
 * started. A test starts this launcher as a process of its own, so the
 * platform it defines lives and dies with that process: nothing the installer
 * ships reads the platform from a flag, an environment variable or a file.
 *
 * Node built-ins only, and nothing the module ships is loaded before the CLI.
 */

'use strict';

const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const http = require('node:http');
const https = require('node:https');
const path = require('node:path');
const { Readable } = require('node:stream');

/** The address a request names, from a URL, a string or request options. */
function address(target) {
  if (typeof target === 'string' || target instanceof URL) return String(target);
  const options = target || {};
  return `${options.protocol || 'https:'}//${options.hostname || options.host || ''}${options.path || '/'}`;
}

/** A stand-in for `get` and `request`: records the address, answers with the latest version. */
function served(latest, requestsFile) {
  return (target, options, callback) => {
    const respond = typeof options === 'function' ? options : callback;
    fs.appendFileSync(requestsFile, `${address(target)}\n`);
    const request = new EventEmitter();
    request.end = () => request;
    request.write = () => true;
    request.destroy = () => request;
    request.setTimeout = () => request;
    process.nextTick(() => {
      const response = Readable.from([JSON.stringify({ version: latest })]);
      response.statusCode = 200;
      response.headers = { 'content-type': 'application/json' };
      if (respond) respond(response);
      else request.emit('response', response);
    });
    return request;
  };
}

function main() {
  const [platform, latest, requestsFile, cli, ...args] = process.argv.slice(2);
  if (!cli) {
    console.error('usage: launch-cli-as.js <platform> <latest-version> <requests-file> <cli> [argument ...]');
    process.exit(2);
  }
  if (platform !== '-') {
    Object.defineProperty(process, 'platform', { value: platform, enumerable: true, configurable: true, writable: false });
  }
  const answer = served(latest, requestsFile);
  for (const transport of [http, https]) {
    transport.get = answer;
    transport.request = answer;
  }
  const script = path.resolve(cli);
  process.argv = [process.argv[0], script, ...args];
  require(script);
}

main();
