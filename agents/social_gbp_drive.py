"""
Google Business Profile (GBP) -> Google Drive Drop Exporter (For Gemini Web)
===========================================================================
Uses Lokesh's ALREADY-AUTHORIZED Google Workspace Drive OAuth token
(`workspace_tools.get_valid_access_token()`) to automatically upload approved
GBP posts (1200x900 PNG + GBP_POST_READY.txt instructions) into:

  Google Drive / Casa-Poki GBP Ready To Post / YYYY-MM-DD_<slug>/

Lokesh can then open Gemini Web and say:
  "Grab the latest post from my 'Casa-Poki GBP Ready To Post' Drive folder
   and publish it to my Google Business Profile."
"""

import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

import workspace_tools

GBP_ROOT_FOLDER_ID = os.environ.get("GBP_DRIVE_FOLDER_ID", "1OK7ihWuP2moj83K_9w8eW6YKO-6zPdVE").strip()
GBP_ROOT_FOLDER_NAME = "GBP posts by Agents"
DRIVE_API = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"


async def _find_or_create_folder(client: httpx.AsyncClient, token: str, name: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    q = f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent_id:
        q += f" and '{parent_id}' in parents"
    r = await client.get(f"{DRIVE_API}/files", params={"q": q, "fields": "files(id,name,webViewLink)"}, headers=headers)
    if r.status_code == 200:
        files = r.json().get("files") or []
        if files:
            return files[0]

    meta: Dict[str, Any] = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
    if parent_id:
        meta["parents"] = [parent_id]
    cr = await client.post(
        f"{DRIVE_API}/files",
        params={"fields": "id,name,webViewLink"},
        headers={**headers, "Content-Type": "application/json"},
        json=meta,
    )
    cr.raise_for_status()
    return cr.json()


async def _upload_multipart_file(
    client: httpx.AsyncClient,
    token: str,
    folder_id: str,
    filename: str,
    mime_type: str,
    content_bytes: bytes,
) -> Dict[str, Any]:
    boundary = "casa_poki_gbp_boundary_928371"
    meta = json.dumps({"name": filename, "parents": [folder_id]}).encode("utf-8")
    body = (
        f"--{boundary}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
    ).encode("utf-8") + meta + (
        f"\r\n--{boundary}\r\n"
        f"Content-Type: {mime_type}\r\n\r\n"
    ).encode("utf-8") + content_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    r = await client.post(
        f"{DRIVE_UPLOAD_API}/files",
        params={"uploadType": "multipart", "fields": "id,name,webViewLink"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
        content=body,
    )
    r.raise_for_status()
    return r.json()


async def export_gbp_post_to_drive(
    title: str,
    caption: str,
    image_path: Optional[str] = None,
    cta_type: str = "Learn more",
    cta_url: str = "https://lokeshchanana.com",
    region: str = "Greater Seattle, WA",
    sources: Optional[list] = None,
) -> Dict[str, Any]:
    """Uploads an approved GBP post bundle (image + copy + Gemini instructions) to Google Drive."""
    token = await workspace_tools.get_valid_access_token()
    if not token:
        return {
            "ok": False,
            "error": "Google Workspace Drive is not authorized yet. Authorize in Workspace settings first.",
        }

    slug = re.sub(r"[^a-z0-9]+", "-", (title or "gbp-update").lower()).strip("-")[:40]
    folder_name = f"{datetime.utcnow().strftime('%Y-%m-%d')}_{slug}"
    safe_caption = re.sub(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", "lokeshchanana.com", caption.strip())

    instructions_md = f"""# Google Business Profile (GBP) Post — Ready To Publish

**Status:** OWNER APPROVED (Ready for Gemini Web -> GBP)
**Target Business Profile:** Lokesh Chanana (Loki) — Real Broker LLC
**Region / Local SEO Focus:** {region}
**Recommended CTA Button:** {cta_type}
**CTA Link:** {cta_url}

---

## Exact GBP Post Copy (Copy & Paste)

{safe_caption[:1480]}

---

## Attached Visual
- File: `gbp_post_image.png` (1200x900 4:3 GBP-optimized static graphic)

## Verified Sources
{chr(10).join('- ' + s for s in (sources or ['Local WA Market Research']))}

---

## Quick Prompt For Gemini Web
> Open the latest folder inside my Google Drive folder "{GBP_ROOT_FOLDER_NAME}", read `GBP_POST_READY.md`, attach `gbp_post_image.png`, and create a new Google Business Profile Update post with CTA "{cta_type}" linking to {cta_url}.
"""

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if GBP_ROOT_FOLDER_ID:
                root_id = GBP_ROOT_FOLDER_ID
            else:
                root_folder = await _find_or_create_folder(client, token, GBP_ROOT_FOLDER_NAME)
                root_id = root_folder["id"]
            post_folder = await _find_or_create_folder(client, token, folder_name, parent_id=root_id)

            uploaded: List[Dict[str, Any]] = []
            public_image_url = ""

            if image_path and os.path.exists(image_path):
                with open(image_path, "rb") as f:
                    img_bytes = f.read()
                img_res = await _upload_multipart_file(
                    client, token, post_folder["id"], "gbp_post_image.png", "image/png", img_bytes
                )
                img_id = img_res.get("id")
                if img_id:
                    perm_r = await client.post(
                        f"{DRIVE_API}/files/{img_id}/permissions",
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                        json={"role": "reader", "type": "anyone"},
                    )
                    if perm_r.status_code in (200, 201):
                        public_image_url = f"https://drive.google.com/uc?export=view&id={img_id}"
                        img_res["public_url"] = public_image_url
                uploaded.append(img_res)

            public_url_line = (
                f"- **Public Image URL (Temporary until published):** {public_image_url}\n"
                if public_image_url
                else ""
            )
            instructions_md = instructions_md.replace(
                "## Verified Sources",
                f"{public_url_line}\n## Verified Sources",
            )
            instructions_md = instructions_md.replace(
                "attach `gbp_post_image.png`, and create",
                "use the `Public Image URL` (or attach `gbp_post_image.png`), create",
            ) + "\n> After submitting, create an empty `PUBLISHED.txt` file in this subfolder so the temporary public image link is automatically revoked.\n"

            md_res = await _upload_multipart_file(
                client, token, post_folder["id"], "GBP_POST_READY.md", "text/markdown", instructions_md.encode("utf-8")
            )
            uploaded.insert(0, md_res)

        return {
            "ok": True,
            "root_folder": GBP_ROOT_FOLDER_NAME,
            "folder_name": folder_name,
            "folder_url": post_folder.get("webViewLink", ""),
            "public_image_url": public_image_url,
            "files": uploaded,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


async def cleanup_published_gbp_assets(max_age_hours: int = 72) -> Dict[str, Any]:
    """
    Revokes temporary 'anyone' public permissions on gbp_post_image.png files
    once a subfolder has PUBLISHED.txt OR is older than max_age_hours.
    """
    token = await workspace_tools.get_valid_access_token()
    if not token:
        return {"ok": False, "error": "Google Workspace Drive is not authorized."}

    headers = {"Authorization": f"Bearer {token}"}
    revoked: List[Dict[str, Any]] = []
    scanned = 0

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            q = (
                f"'{GBP_ROOT_FOLDER_ID}' in parents and "
                f"mimeType = 'application/vnd.google-apps.folder' and trashed = false"
            )
            r = await client.get(
                f"{DRIVE_API}/files",
                params={"q": q, "fields": "files(id,name,createdTime)", "pageSize": 50},
                headers=headers,
            )
            r.raise_for_status()
            subfolders = r.json().get("files") or []

            now = datetime.now(timezone.utc)
            for folder in subfolders:
                scanned += 1
                fid = folder["id"]
                cr_str = folder.get("createdTime") or ""
                age_hours = 0.0
                if cr_str:
                    try:
                        cr_dt = datetime.fromisoformat(cr_str.replace("Z", "+00:00"))
                        age_hours = (now - cr_dt).total_seconds() / 3600.0
                    except Exception:
                        pass

                fr = await client.get(
                    f"{DRIVE_API}/files",
                    params={"q": f"'{fid}' in parents and trashed = false", "fields": "files(id,name)"},
                    headers=headers,
                )
                if fr.status_code != 200:
                    continue
                children = fr.json().get("files") or []
                names_lower = {c["name"].lower(): c for c in children}
                is_published = "published.txt" in names_lower or "published.md" in names_lower

                if not (is_published or age_hours >= max_age_hours):
                    continue

                img_file = names_lower.get("gbp_post_image.png")
                if not img_file:
                    continue

                pr = await client.get(
                    f"{DRIVE_API}/files/{img_file['id']}/permissions",
                    params={"fields": "permissions(id,type)"},
                    headers=headers,
                )
                if pr.status_code != 200:
                    continue
                for perm in pr.json().get("permissions") or []:
                    if perm.get("type") == "anyone":
                        dr = await client.delete(
                            f"{DRIVE_API}/files/{img_file['id']}/permissions/{perm['id']}",
                            headers=headers,
                        )
                        if dr.status_code in (200, 204):
                            revoked.append({
                                "folder": folder["name"],
                                "file_id": img_file["id"],
                                "reason": "PUBLISHED.txt" if is_published else f"age>{max_age_hours}h",
                            })

        return {"ok": True, "scanned_folders": scanned, "revoked": revoked}
    except Exception as e:
        return {"ok": False, "error": str(e)}
