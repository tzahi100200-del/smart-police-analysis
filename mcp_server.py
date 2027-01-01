from mcp.server.fastmcp import FastMCP
import tools, rag

mcp = FastMCP("PoliceDispatchServer")

for fn in (
    tools.dataset_info, tools.describe, tools.aggregate, tools.top, tools.filter_rows,
    tools.audit_district_sla,                                   # upgrade 2
    rag.search_docs,
    tools.set_filters, tools.set_chart, tools.highlight_rows,
    tools.draw_threshold_line,                                  # upgrade 1
):
    mcp.add_tool(fn)

if __name__ == "__main__":
    mcp.run()
