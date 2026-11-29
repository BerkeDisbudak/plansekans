import asyncio


def test_mcp_exposes_agent_tools(data):
    import mcp_server

    names = {tool.name for tool in asyncio.run(mcp_server.mcp.list_tools())}
    assert {"pending_assignments", "return_draft", "production_brief", "read_project"} <= names
