"""
Social Studio v3 FastAPI Router (Vetted WA RSS Gatherer, Editorial Council,
Hard Fact-Check Gate, Bespoke Visual Studio, Loki & Poki Album Sync & GBP Drive)
=================================================================================
"""

import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

import google_photos_picker
import postiz_client
import social_db
import social_gbp_drive
import social_html_studio
import social_pipeline
import social_research
import social_tools
import web_research
import workspace_tools

router = APIRouter(prefix="/api/manager/social", tags=["Social Studio v3"])


class ApprovePostRequest(BaseModel):
    scheduled_for: Optional[str] = None
    integration_id: Optional[str] = None
    edited_caption: Optional[str] = None


class RevisePostRequest(BaseModel):
    revision_notes: str


class RejectPostRequest(BaseModel):
    reason_tag: str = "other"
    note: str = ""


class AssetStatusRequest(BaseModel):
    approval_status: str
    subject_tag: Optional[str] = None


class PipelineRunRequest(BaseModel):
    mode: str = "rss_cycle"  # 'rss_cycle' | 'ig_cadence_check' | 'ig_reminder' | 'ig_reminder_humor' | 'ig_reminder_local' | 'custom'
    custom_topic: str = ""
    use_agy: bool = True


class SharedAlbumImportRequest(BaseModel):
    album_url: str
    subject_tag: str = "loki_and_poki"
    label: str = "Loki & Poki Album"


class RssFeedCreateRequest(BaseModel):
    name: str
    url: str
    priority: int = 2
    feed_category: str = "real_estate_news"
    counties: List[str] = ["WA State"]
    max_age_hours: int = 168
    max_items_per_poll: int = 3
    requires_re_filter: bool = True


class RssFeedPatchRequest(BaseModel):
    enabled: Optional[bool] = None
    priority: Optional[int] = None
    max_age_hours: Optional[int] = None
    max_items_per_poll: Optional[int] = None
    requires_re_filter: Optional[bool] = None


class RssItemDraftRequest(BaseModel):
    platform: str = "twitter"
    visual_mode: str = "text_only"
    use_agy: bool = True


class ContentIdeaRequest(BaseModel):
    source_url: str = ""
    notes: str = ""
    use_agy: bool = True


class GenerateSampleRequest(BaseModel):
    platform: str = "instagram_post"
    archetype: Optional[str] = None
    visual_mode: str = "animated_avatar"
    subject_preference: str = ""
    mood_preference: str = ""
    pillar: str = "custom"
    kicker: str = "WESTERN WASHINGTON"
    region: str = "King, Pierce, Thurston & Snohomish, WA"
    title: str = "What Western WA Buyers Should Check Before Touring"
    subheadline: str = "Clear local perspective without national clickbait"
    caption: str = ""
    stats: Optional[List[Dict[str, Any]]] = None
    bullet_points: Optional[List[str]] = None
    sources: Optional[List[str]] = None
    asset_id: Optional[str] = None


@router.get("/overview")
async def social_overview() -> Dict[str, Any]:
    social_db.init_social_db()
    posts = social_db.list_social_posts(status="ALL", limit=60)
    assets = social_db.list_media_assets()
    briefs = social_db.list_research_briefs(limit=15)
    cadence = social_db.list_cadence_rules()
    analytics = social_db.get_analytics_summary()
    feedback = social_db.list_feedback_memory(limit=15)
    rss_feeds = social_db.list_rss_feeds()
    rss_items = social_db.list_rss_items(vetting_status="ALL", limit=45)
    saved_albums = social_db.list_saved_albums()
    postiz_status = await postiz_client.check_status()
    ws_status = workspace_tools.get_workspace_status()
    return {
        "ok": True,
        "version": "3.0",
        "static_only_mode": True,
        "ig_posts_last_7d": social_db.count_recent_instagram_posts(days=7),
        "ig_weekly_target": "2–3",
        "last_reminder_days_ago": social_db.get_last_reminder_post_age_days(),
        "visual_styles": [{"id": s["id"], "label": s["label"]} for s in social_html_studio.VISUAL_STYLES],
        "posts": posts,
        "assets": assets,
        "briefs": briefs,
        "rss_feeds": rss_feeds,
        "rss_items": rss_items,
        "saved_albums": saved_albums,
        "cadence": cadence,
        "analytics": analytics,
        "feedback_memory": feedback,
        "ideas": social_db.list_social_ideas(limit=30),
        "search_quota": web_research.get_search_quota_status(),
        "postiz": postiz_status,
        "gdrive_gbp_ready": bool(ws_status.get("authorized")),
        "google_photos": {
            "configured": google_photos_picker.is_configured(),
            "connected": bool(social_db.get_oauth_token("google_photos")),
            "shared_album_supported": True,
        },
    }


@router.post("/pipeline/run")
async def run_pipeline(req: PipelineRunRequest) -> Dict[str, Any]:
    return await social_pipeline.run_autonomous_social_pipeline(
        mode=req.mode,
        custom_topic=req.custom_topic,
        use_agy=req.use_agy,
    )


@router.post("/research/run")
async def run_research(mode: str = Query(default="rss_gather"), include_p3: bool = Query(default=False)) -> Dict[str, Any]:
    return await social_research.gather_vetted_wa_rss(include_p3=(include_p3 or mode == "weekly"))


# --- Vetted WA RSS Feed Registry & Items Endpoints ---

@router.get("/rss/feeds")
def list_rss_feeds() -> Dict[str, Any]:
    social_db.init_social_db()
    return {"ok": True, "feeds": social_db.list_rss_feeds()}


@router.post("/rss/feeds")
def add_rss_feed(req: RssFeedCreateRequest) -> Dict[str, Any]:
    social_db.init_social_db()
    if not req.url.strip().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Feed URL must start with http:// or https://")
    feed = social_db.upsert_rss_feed(
        name=req.name,
        url=req.url,
        priority=req.priority,
        feed_category=req.feed_category,
        counties=req.counties,
        max_age_hours=req.max_age_hours,
        max_items_per_poll=req.max_items_per_poll,
        requires_re_filter=req.requires_re_filter,
    )
    return {"ok": True, "feed": feed}


@router.patch("/rss/feeds/{feed_id}")
def patch_rss_feed(feed_id: str, req: RssFeedPatchRequest) -> Dict[str, Any]:
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    updated = social_db.update_rss_feed(feed_id, **updates)
    if not updated:
        raise HTTPException(status_code=404, detail="RSS feed not found")
    return {"ok": True, "feed": updated}


@router.delete("/rss/feeds/{feed_id}")
def remove_rss_feed(feed_id: str) -> Dict[str, Any]:
    ok = social_db.delete_rss_feed(feed_id)
    if not ok:
        raise HTTPException(status_code=404, detail="RSS feed not found")
    return {"ok": True, "deleted": feed_id}


@router.post("/rss/gather")
async def gather_rss_now(include_p3: bool = Query(default=False)) -> Dict[str, Any]:
    return await social_research.gather_vetted_wa_rss(include_p3=include_p3)


@router.get("/rss/items")
def list_rss_items(status: str = "ALL", limit: int = 40) -> Dict[str, Any]:
    social_db.init_social_db()
    return {"ok": True, "items": social_db.list_rss_items(vetting_status=status, limit=limit)}


@router.post("/rss/items/{item_id}/draft")
async def draft_from_rss_item(item_id: str, req: RssItemDraftRequest) -> Dict[str, Any]:
    item = social_db.get_rss_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="RSS item not found")
    cite = social_pipeline._format_source_citation([item])
    vmode = req.visual_mode
    if req.platform.startswith("instagram") and vmode == "text_only":
        vmode = "bespoke_html"
    res = await social_pipeline.draft_verify_and_render_post(
        rss_items=[item],
        platform=req.platform,
        visual_mode=vmode,
        post_category="market_update",
        angle=f"Owner-selected WA RSS article from {cite}",
        source_citation=cite,
        editorial_rationale=f"Drafted directly from vetted RSS article ({item['source_name']}).",
        use_agy=req.use_agy,
    )
    if res.get("ok") and res.get("post"):
        social_db.update_rss_item_decision(item_id, vetting_status="USED", post_id=res["post"]["id"])
        return res
    raise HTTPException(status_code=422, detail=res.get("reason", "Draft blocked by Audrey Fact-Check Gate"))


@router.get("/posts")
def list_posts(status: str = "ALL") -> Dict[str, Any]:
    social_db.init_social_db()
    return {"ok": True, "posts": social_db.list_social_posts(status=status)}


@router.post("/posts/generate")
async def generate_post(req: GenerateSampleRequest) -> Dict[str, Any]:
    caption = req.caption.strip() or (
        f"{req.title} ({req.region}). Local Western Washington perspective matters more than national clickbait.\n\n"
        "Lokesh Chanana (Loki) | Real Broker LLC"
    )
    return await social_tools.execute_social_tool(
        "social_render_content",
        {
            "platform": req.platform,
            "archetype": req.archetype,
            "visual_mode": req.visual_mode,
            "subject_preference": req.subject_preference,
            "mood_preference": req.mood_preference,
            "pillar": req.pillar,
            "kicker": req.kicker,
            "region": req.region,
            "title": req.title,
            "subheadline": req.subheadline,
            "caption": caption,
            "stats": req.stats or [],
            "bullet_points": req.bullet_points or [],
            "sources": req.sources or [],
            "asset_id": req.asset_id,
        },
    )


@router.post("/posts/{post_id}/suggest-slot")
async def suggest_post_slot(post_id: str) -> Dict[str, Any]:
    res = await social_tools.suggest_cadence_slot(post_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Post not found"))
    return res


@router.post("/posts/{post_id}/approve")
async def approve_post(post_id: str, req: ApprovePostRequest) -> Dict[str, Any]:
    return await social_tools.approve_and_schedule_post(
        post_id=post_id,
        scheduled_for=req.scheduled_for,
        integration_id=req.integration_id,
        edited_caption=req.edited_caption,
    )


@router.post("/posts/{post_id}/export-gbp")
async def export_gbp(post_id: str) -> Dict[str, Any]:
    post = social_db.get_social_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    img = (post.get("media_paths") or [None])[0]
    exp = await social_gbp_drive.export_gbp_post_to_drive(
        title=post["title"],
        caption=post["caption"],
        image_path=img,
        sources=post.get("sources") or [],
    )
    if exp.get("ok"):
        social_db.update_social_post(post_id, status="EXPORTED_GDRIVE_GBP", gdrive_export_url=exp.get("folder_url", ""))
    return exp


@router.post("/posts/{post_id}/revise")
async def revise_post(post_id: str, req: RevisePostRequest) -> Dict[str, Any]:
    updated = social_db.update_social_post(
        post_id, status="REVISION_REQUESTED", revision_notes=req.revision_notes
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Post not found")
    social_db.record_feedback_memory(
        feedback_type="revision",
        post_id=post_id,
        reason_tag="owner_revision",
        lesson=f"Revision requested on {updated['platform']} ({updated.get('visual_style') or updated.get('archetype','')}): {req.revision_notes}",
        platform=updated["platform"],
        archetype=updated.get("archetype", ""),
    )
    res = await social_pipeline.revise_social_post(post_id, req.revision_notes)
    if not res.get("ok"):
        raise HTTPException(status_code=502, detail=res.get("error", "Revision AI failed"))
    return res


@router.post("/posts/{post_id}/reject")
def reject_post(post_id: str, req: Optional[RejectPostRequest] = None) -> Dict[str, Any]:
    updated = social_db.update_social_post(post_id, status="REJECTED")
    if not updated:
        raise HTTPException(status_code=404, detail="Post not found")
    reason_tag = req.reason_tag if req else "rejected"
    note = (req.note if req else "").strip()
    lesson = f"Owner rejected {updated['platform']} ({updated.get('visual_style') or updated.get('archetype','')}) titled '{updated['title'][:60]}' — reason: {reason_tag}"
    if note:
        lesson += f" ({note})"
    social_db.record_feedback_memory(
        feedback_type="rejection",
        post_id=post_id,
        reason_tag=reason_tag,
        lesson=lesson,
        platform=updated["platform"],
        archetype=updated.get("archetype", ""),
    )
    return {"ok": True, "post": updated}


@router.delete("/posts/{post_id}")
def delete_post(post_id: str) -> Dict[str, Any]:
    ok = social_db.delete_social_post(post_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Post not found")
    return {"ok": True, "deleted": post_id}


@router.get("/assets")
def list_assets(asset_type: Optional[str] = None, subject_tag: Optional[str] = None) -> Dict[str, Any]:
    social_db.init_social_db()
    return {"ok": True, "assets": social_db.list_media_assets(asset_type=asset_type, subject_tag=subject_tag)}


@router.post("/assets/{asset_id}/status")
def update_asset_status(asset_id: str, req: AssetStatusRequest) -> Dict[str, Any]:
    try:
        updated = social_db.update_media_asset_status(asset_id, req.approval_status, subject_tag=req.subject_tag)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"ok": True, "asset": updated}


@router.delete("/assets/{asset_id}")
def reject_and_delete_asset(asset_id: str) -> Dict[str, Any]:
    ok = social_db.delete_media_asset(asset_id, remove_file=True)
    if not ok:
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"ok": True, "deleted": asset_id}


@router.post("/assets/upload")
async def upload_photo(
    file: UploadFile = File(...),
    title: Optional[str] = Query(default=None),
    subject_tag: str = Query(default="loki_and_poki"),
) -> Dict[str, Any]:
    photo_dir = os.path.join(social_db.SOCIAL_DIR, "photos")
    os.makedirs(photo_dir, exist_ok=True)
    ext = os.path.splitext(file.filename or "photo.jpg")[1].lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="Only JPG, PNG, or WEBP images are supported")
    dest = os.path.join(photo_dir, f"upload_{subject_tag}_{uuid.uuid4().hex[:10]}{ext}")
    content = await file.read()
    with open(dest, "wb") as f:
        f.write(content)
    asset = social_db.register_media_asset(
        asset_type="photo",
        title=title or file.filename or "Uploaded Photo",
        file_path=dest,
        pose_or_tags=f"upload,personal,{subject_tag}",
        source="upload",
        subject_tag=subject_tag,
        approval_status="APPROVED",
    )
    return {"ok": True, "asset": asset}


@router.post("/google-photos/import-album")
async def import_google_photos_shared_album(req: SharedAlbumImportRequest) -> Dict[str, Any]:
    return await google_photos_picker.import_shared_album(
        album_url=req.album_url,
        subject_tag=req.subject_tag,
        label=req.label,
    )


@router.post("/google-photos/sync-album/{album_id}")
async def sync_saved_album(album_id: str) -> Dict[str, Any]:
    albums = social_db.list_saved_albums()
    target = next((a for a in albums if a["id"] == album_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Saved album not found")
    return await google_photos_picker.import_shared_album(
        album_url=target["album_url"],
        subject_tag=target.get("subject_tag") or "loki_and_poki",
        label=target.get("label") or "Loki & Poki Album",
    )


@router.get("/media-file")
def serve_media_file(path: str = Query(...), download: bool = Query(False)):
    real_base = os.path.realpath(social_db.SOCIAL_DIR)
    real_target = os.path.realpath(path)
    if not real_target.startswith(real_base + os.sep) or not os.path.exists(real_target):
        raise HTTPException(status_code=404, detail="Media file not found")
    if download:
        return FileResponse(real_target, filename=os.path.basename(real_target))
    return FileResponse(real_target)


@router.post("/analytics/sync")
async def sync_analytics() -> Dict[str, Any]:
    res = await social_tools.sync_analytics_and_reels()
    cadence = social_tools.compute_adaptive_cadence()
    return {"ok": True, "sync": res, "cadence": cadence["rules"]}


@router.get("/google-photos/auth-url")
def google_photos_auth_url() -> Dict[str, Any]:
    return google_photos_picker.get_auth_url()


@router.get("/google-photos/callback")
async def google_photos_callback(code: str = Query(...)) -> HTMLResponse:
    res = await google_photos_picker.exchange_code(code)
    if res.get("ok"):
        return HTMLResponse("<h3>Google Photos Connected! You may close this window and return to Social Studio.</h3>")
    return HTMLResponse(f"<h3>Connection error: {res.get('error')}</h3>", status_code=400)


@router.post("/google-photos/session")
async def create_google_photos_session() -> Dict[str, Any]:
    return await google_photos_picker.create_picker_session()


@router.get("/google-photos/session/{session_id}")
async def poll_google_photos_session(session_id: str) -> Dict[str, Any]:
    return await google_photos_picker.poll_and_import_session(session_id)


@router.get("/ideas")
def list_ideas() -> Dict[str, Any]:
    return {"ok": True, "ideas": social_db.list_social_ideas(limit=30)}


@router.post("/ideas")
async def submit_content_idea(req: ContentIdeaRequest) -> Dict[str, Any]:
    if not req.source_url.strip() and not req.notes.strip():
        raise HTTPException(status_code=400, detail="Provide a Reel/post URL or idea notes.")
    return await social_pipeline.evaluate_content_idea(
        source_url=req.source_url,
        notes=req.notes,
        use_agy=req.use_agy,
    )


@router.post("/ideas/{idea_id}/draft")
async def draft_from_idea(idea_id: str) -> Dict[str, Any]:
    res = await social_pipeline.draft_post_from_idea(idea_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Idea not found"))
    return res


@router.delete("/ideas/{idea_id}")
def delete_idea(idea_id: str) -> Dict[str, Any]:
    ok = social_db.delete_social_idea(idea_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Idea not found")
    return {"ok": True, "deleted": idea_id}
