#!/bin/sh
# Old name of askrgarden-cli, kept so existing scripts and MCP configurations keep working.
exec "$(cd "$(dirname "$0")" && pwd)/askrgarden-cli.sh" "$@"
