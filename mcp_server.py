# /// script
# dependencies = ["mcp==1.30.0"]
# ///
"""Local stdio bridge. Run in the host account's chosen agent client."""
import json
from typing import Any
from mcp.server.fastmcp import FastMCP, Image
from mcp.types import ImageContent, ToolAnnotations
import store
import jobs
import editorial
import production
import voice_direction

mcp=FastMCP("Plansekans")
read_only=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)

@mcp.tool(annotations=read_only)
def list_projects() -> list[dict]:
    """List the shared studio projects, formats and revision numbers."""
    return store.projects()

@mcp.tool(annotations=read_only)
def read_project(project_id:str) -> dict:
    """Read sources, script, scenes, actual metrics, review and human decisions."""
    return store.get(project_id)

@mcp.tool()
def create_project(title:str, format:str="Shorts") -> dict:
    """Create a project in the two-person studio. Formats: Shorts or Belgesel."""
    return store.create(title,format)

@mcp.tool()
def update_project(project_id:str, revision:int, changes:dict[str,Any]) -> dict:
    """Edit title, brief, research, script, scenes, review, metrics or analysis. Use the revision read. Scene keys: title, voice, seconds, style (diorama/engraving/miniature), objects. Each object has shape (box/sphere/cylinder/ship/lock), position [x,y,z], size [x,y,z], color #RRGGBB and optional end position. z is up. Cite sources in research. Never fabricate observed metrics."""
    return store.update(project_id,revision,changes)

@mcp.tool()
def add_review_note(project_id:str,revision:int,text:str) -> dict:
    """Append an attributed agent note for both editors."""
    return store.note(project_id,revision,"MCP ajanı",text)

@mcp.tool(annotations=read_only)
def list_visual_repositories() -> list[dict]:
    """Read the researched visual production repository catalogue and limitations."""
    return json.loads((store.ROOT/"repos.json").read_text(encoding="utf-8-sig"))

@mcp.tool(annotations=read_only)
def pending_assignments(provider:str) -> list[dict]:
    """Get assignments with immutable method_guide, skills, brief_snapshot and, for URL analysis, video_evidence. Use the supplied guide and evidence. Submit via return_draft."""
    return jobs.assignments(provider)

@mcp.tool(annotations=read_only)
def production_brief(project_id:str) -> dict:
    """Read one shared production brief: audience, promise, references, quality criteria, target runtime/word count and narrator direction."""
    return production.report(store.get(project_id))

@mcp.tool(annotations=read_only)
def youtube_task_inputs(kind:str,project_id:str,request:dict[str,Any]|None=None) -> dict:
    """Resolve an editorial task's method guide and available data: verified metrics and competitor snapshots, or the requested video transcript or comment sample. Pass kind and request returned by pending_assignments."""
    spec=editorial.TASKS[kind]
    import studio_skills
    project=store.get(project_id)
    method=studio_skills.bundle(kind,project)
    req=jobs.clean_request(request or {})
    data={"guide":studio_skills.method_text(method),"skills":studio_skills.skill_trace(method),
          "sample":editorial.evidence(spec,req),"production_brief":production.report(project)|voice_direction.for_task(kind,project)}
    if kind=="video-url":
        import youtube
        data["video_evidence"]=youtube.inspect(req.get("url",""),req.get("sample",""))
    if kind in ("analysis","competitor","research"):
        from performance import agent_context
        data["performance"]=agent_context(project_id)
    return data

@mcp.tool(annotations=read_only)
def qa_frames(job_id:str) -> list[ImageContent]:
    """For a qa_review assignment: the 6 evenly spaced keyframes (JPEG) of the render under review. Inspect overflowing text, legibility and the Reels/Shorts safe area."""
    return [Image(path=str(path)).to_image_content() for path in jobs.qa_frames(job_id)]

@mcp.tool()
def return_draft(job_id:str,output:str) -> dict:
    """Submit your completed Turkish editorial draft to the shared review queue. For a scene plan output must be a JSON array. An editor can review and apply it in the studio."""
    return jobs.deliver(job_id,output)

if __name__=="__main__":
    store.initialize()
    mcp.run()
