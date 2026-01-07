#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Credit.PT MCP Server"""
import sys
import asyncio

from src.core.server import main

if __name__ == "__main__":
    # MCP는 JSON-RPC 통신을 사용하므로 stdout에 아무것도 출력하면 안됨
    # 디버그 메시지는 stderr로만 출력
    asyncio.run(main())
