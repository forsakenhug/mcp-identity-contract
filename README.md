# MCP Identity Contract

A read-only, offline checker for captured MCP JSON-RPC initialize replies. Verify that each required transport advertises the intended server name and package version, rather than a dependency's version. The checker does not connect to a server, discover tools, run commands or install packages.

Requires Python 3.10+ and the standard library.

## Fixture

Capture replies in a trusted test environment, using synthetic inputs. Supply the independently verified application identity (for example, its installed package metadata) and the transports expected to support initialization.

```json
{
  "expected": {"name": "fixture-server", "version": "1.2.3"},
  "required_transports": ["stdio", "http"],
  "captures": [
    {"transport": "stdio", "reply": {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-11-25", "capabilities": {}, "serverInfo": {"name": "fixture-server", "version": "1.2.3"}}}},
    {"transport": "http", "reply": {"jsonrpc": "2.0", "id": 2, "result": {"protocolVersion": "2025-11-25", "capabilities": {}, "serverInfo": {"name": "fixture-server", "version": "1.2.3"}}}}
  ]
}
```

```sh
python mcp_identity_contract.py fixture.json
python -m unittest -v
```

Exit 0: all required transport captures present and matching. Exit 1: missing or duplicate captures, error replies, invalid initialize envelope or identity mismatch. Exit 2: invalid fixture/configuration. Extra transport captures are also checked. The protocol version is required but may differ across clients; the checker does not validate every MCP schema field or negotiate a protocol. Name and version compare exactly. Reports contain transport labels and problem codes, not response bodies or observed identity values. Keep labels synthetic and omit unrelated data.

## Regression motivation

[OCTAVE MCP #584](https://github.com/elevanaltd/octave-mcp/issues/584), upstream revision `fc4589c9195cf69f5f6b88467d4876e49e8734be`: the application version is 1.16.0, while the reviewed constructors produce a server version of 1.30.0 (the SDK version). An in-memory MCP client initialization from the stdio constructor and an in-process HTTP POST through the reviewed ASGI wrapper both returned 1.30.0. The explicit-version control returned 1.16.0. The checker detected both mismatches. The reproduction used isolated constructors without registering application tools; it did not open real sockets, run the application's stdio subprocess, or change upstream code.

MIT.
