"""Display-ready views of pipeline results, so the pages only lay them out."""
import os
from pathlib import Path

from generate import usage_total
from schemas import AdImage, PlanItem, RunResult

FORMAT = {"reddit_post": "Reddit post", "social_post": "Social post", "short_ad": "Short ad", "stat_card": "Stat card"}


def plan_view(index: int, item: PlanItem) -> dict:
    b = item.brief
    return {"index": index, "pain": b.pain, "origin": b.origin.capitalize(), "format": FORMAT[b.format],
            "hemut_feature": b.hemut_feature, "reason": item.reason}


def ad_view(text: str, needs_approval: bool, image: AdImage | None) -> dict:
    """render_post joins title, body and '<cta text> <url>' with blank lines."""
    parts = text.split("\n\n")
    cta_text, _, url = parts[-1].rpartition(" ") if len(parts) > 1 else ("", "", "")
    return {"title": parts[0], "body": "\n\n".join(parts[1:-1]), "cta_text": cta_text, "cta_url": url,
            "needs_approval": needs_approval, "image": Path(image.path).name if image else None,
            "caption": image.caption if image else None}


def result_view(r: RunResult) -> dict:
    ads = []
    for i, attempts in enumerate(r.drafts):  # drafts that never passed the checks are not shown
        last = attempts[-1] if attempts else None
        if last and not last.violations and last.rendered_text:
            image = r.images[i] if i < len(r.images) else None
            ads.append(ad_view(last.rendered_text, bool(last.raw_post and last.raw_post.requires_approval), image))
    out = {"pain": r.brief.pain if r.brief else "", "status": r.status, "ads": ads}
    if os.environ.get("SHOW_API_USE") == "1":
        out["usage"] = usage_total(r.usage)
    return out
