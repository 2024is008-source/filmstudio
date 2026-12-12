#!/usr/bin/env python3
"""Find documentary images, prepare illustration slots, and render with FilmStudio."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "skills" / "cinematic-film" / "scripts"))

import documentary
from fetch_commons import IIPROP, api, download, info, search_pages

FREE_LICENCE = re.compile(r"(?:public domain(?: mark)?|pdm|pd(?:-[\w-]+)?|cc[\s-]*0|cc[\s-]*by(?:[\s-]*sa)?)(?:\s+\d+(?:\.\d+)?)?", re.I)
ASSET_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)


def write_json(path, value):
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(path)


def project_data(project):
    return (documentary.read_json(project / "timeline.json"),
            documentary.read_json(project / "assets.json"))


def archival_info(page):
    item = info(page)
    if not (item["mime"] in ("image/jpeg", "image/png", "image/webp", "image/tiff")
            and FREE_LICENCE.fullmatch(item["license"].strip()) and item["source"] and item["credit"]):
        return None
    if max(item["w"] or 0, item["h"] or 0) > 3200 and item["thumb"]:
        item["url"] = item["thumb"]
    return item if item["url"] else None


def candidates(query, limit):
    return [asset for page in search_pages(query, limit) if (asset := archival_info(page))]


def new_project(args):
    args.project.mkdir(parents=True, exist_ok=False)
    write_json(args.project / "timeline.json", {
        "title": args.title, "seconds": 10,
        "shots": [{"asset": "opening", "seconds": 10, "captions": []}],
    })
    write_json(args.project / "assets.json", {
        "opening": {"kind": "image", "provenance": "archive", "query": args.title},
    })
    print(f"Created {args.project}. Edit timeline.json to plan the film.")


def search(args):
    print(json.dumps(candidates(args.query, args.limit), indent=2, ensure_ascii=True))


def asset_id(value):
    if not ASSET_ID.fullmatch(value):
        raise argparse.ArgumentTypeError("use a lowercase asset ID such as 'opening-photo'")
    return value


def referenced_assets(plan, assets):
    for key in dict.fromkeys(shot["asset"] for shot in plan["shots"]):
        if key not in assets:
            raise ValueError(f"timeline asset {key!r} needs an entry in assets.json")
        yield key, assets[key]


def stored(project, asset):
    if asset.get("file"):
        target = (project / asset["file"]).resolve()
        if not target.is_relative_to(project):
            raise ValueError(f"asset file must be inside the project: {asset['file']}")
        return target
    return None


def plan_images(args):
    plan, assets = project_data(args.project)
    report = {}
    for key, asset in referenced_assets(plan, assets):
        path = stored(args.project, asset)
        if path and path.is_file():
            report[key] = {"status": "ready", "file": asset["file"]}
        elif asset.get("provenance") == "ai":
            report[key] = {"status": "needs_imagegen", "prompt": asset.get("prompt") or "",
                           "purpose": asset.get("purpose") or ""}
        elif asset.get("url"):
            report[key] = {"status": "ready_to_download", "source": asset.get("source")}
        elif asset.get("query"):
            report[key] = {"status": "choose_archive", "query": asset["query"],
                           "candidates": candidates(asset["query"], args.limit)}
        else:
            report[key] = {"status": "source_required"}
    print(json.dumps(report, indent=2, ensure_ascii=True))


def write_image(source, target):
    from PIL import Image, ImageOps

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise ValueError(f"file already exists: {target}")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        temporary = Path(folder) / target.name
        if isinstance(source, str):
            incoming = Path(folder) / "incoming"
            download(source, incoming)
        else:
            incoming = source
        with Image.open(incoming) as image:
            frame = ImageOps.exif_transpose(image).convert("RGB")
            frame.thumbnail((3840, 3840))
            frame.save(temporary, format="JPEG", quality=95, subsampling=0)
        temporary.replace(target)


def select_source(args):
    _, assets = project_data(args.project)
    current = assets.get(args.id, {})
    if current.get("file") or current.get("provenance") == "ai":
        raise ValueError(f"{args.id} already has a source or is reserved for an illustration. Use a new asset ID.")
    title = args.file if args.file.startswith("File:") else f"File:{args.file}"
    pages = (api(action="query", titles=title, redirects=1, **IIPROP).get("query") or {}).get("pages", [])
    found = archival_info(pages[0]) if pages else None
    if found is None:
        raise ValueError(f"{title} is missing, unsupported, or lacks reusable licence and credit information")
    assets[args.id] = {"file": f"media/{args.id}.jpg", "kind": "image", "provenance": "archive",
                       **{key: found[key] for key in ("title", "url", "source", "credit", "license", "license_url")}}
    write_json(args.project / "assets.json", assets)
    print(f"Selected {found['title']} for {args.id}")


def select_archive_url(args):
    _, assets = project_data(args.project)
    current = assets.get(args.id, {})
    if current.get("file") or current.get("provenance") == "ai":
        raise ValueError(f"{args.id} already has a source or is reserved for an illustration. Use a new asset ID.")
    if any(urlparse(url).scheme != "https" or not urlparse(url).hostname for url in (args.url, args.source)):
        raise ValueError("the image and its archive record must both have HTTPS URLs")
    if not all(value.strip() for value in (args.title, args.credit, args.license)):
        raise ValueError("provide the archive's title, credit and reuse terms")
    assets[args.id] = {"file": f"media/{args.id}.jpg", "kind": "image", "provenance": "archive", "title": args.title,
                       "url": args.url, "source": args.source, "credit": args.credit, "license": args.license}
    write_json(args.project / "assets.json", assets)
    print(f"Selected {args.title} for {args.id}")


def plan_illustration(args):
    _, assets = project_data(args.project)
    if args.id in assets:
        raise ValueError(f"{args.id} already exists. Use a new asset ID for the illustration.")
    if not args.purpose.strip() or not args.prompt.strip():
        raise ValueError("provide a purpose and an image prompt")
    assets[args.id] = {"kind": "image", "provenance": "ai", "purpose": args.purpose, "prompt": args.prompt}
    write_json(args.project / "assets.json", assets)
    print(f"Planned {args.id}. Reference it in the timeline and use ImageGen, then import-ai.")


def import_ai(args):
    _, assets = project_data(args.project)
    slot = assets[args.id]
    if slot.get("provenance") != "ai" or slot.get("file") or not all(slot.get(k, "").strip() for k in ("prompt", "purpose")):
        raise ValueError("use an unused AI slot with a prompt and illustrative purpose in assets.json")
    path = f"media/{args.id}.jpg"
    write_image(args.image.resolve(), stored(args.project, {"file": path}))
    assets[args.id] = {**slot, "file": path, "kind": "image",
                       "title": slot.get("title") or slot["purpose"],
                       "credit": f"{args.tool}, generated for this project", "source": "Generated for this project"}
    write_json(args.project / "assets.json", assets)
    print(f"Imported and labeled {args.id}")


def build(args):
    plan, assets = project_data(args.project)
    if args.preview is not None:
        if not 1 <= args.preview <= len(plan["shots"]):
            raise ValueError("preview shot count must be between 1 and the number of shots")
        plan = {**plan, "shots": plan["shots"][:args.preview]}
    missing = []
    for key, asset in referenced_assets(plan, assets):
        path = stored(args.project, asset)
        if path and path.is_file():
            continue
        if path and asset.get("provenance") == "archive" and asset.get("kind") == "image":
            url = asset.get("url", "")
            if urlparse(url).scheme == "https" and asset.get("license") and asset.get("source") and asset.get("credit"):
                print(f"Downloading {key}", flush=True)
                write_image(url, path)
                continue
        missing.append(key)
    if missing:
        raise ValueError(f"still needs media for {', '.join(missing)}. Run plan for source options and illustration briefs.")
    render = ["--project", str(args.project), "--size", args.size]
    for option in ("preview", "workers"):
        if (value := getattr(args, option)) is not None:
            render += [f"--{option}", str(value)]
    if args.clean:
        render.append("--clean")
    documentary.main(render)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    find = commands.add_parser("search", help="find real images with reusable licences on Wikimedia Commons")
    find.add_argument("query")
    find.add_argument("--limit", type=int, choices=range(1, 51), metavar="1–50", default=12)
    find.set_defaults(handler=search)
    commands_and_handlers = (
        ("new", new_project, "start a documentary project"),
        ("plan", plan_images, "find archive candidates and list illustration briefs"),
        ("source", select_source, "choose a licensed Commons image"),
        ("source-url", select_archive_url, "add an image from NASA, a library, or another archive"),
        ("illustrate", plan_illustration, "add an illustration brief for ImageGen"),
        ("import-ai", import_ai, "import an image from ImageGen and label it in the film"),
        ("build", build, "download selected images and render the documentary"),
    )
    for name, handler, help_text in commands_and_handlers:
        command = commands.add_parser(name, help=help_text, description=help_text)
        command.add_argument("project", type=lambda path: Path(path).resolve())
        command.set_defaults(handler=handler)
        if name == "new":
            command.add_argument("--title", required=True)
        elif name == "plan":
            command.add_argument("--limit", type=int, choices=range(1, 51), metavar="1–50", default=8)
        elif name in ("source", "source-url", "illustrate", "import-ai"):
            command.add_argument("id", type=asset_id)
            if name == "source":
                command.add_argument("file", help="exact Wikimedia Commons File: title")
            elif name == "source-url":
                command.add_argument("url", help="direct image URL")
                for field in ("source", "title", "credit", "license"):
                    command.add_argument(f"--{field}", required=True)
            elif name == "illustrate":
                command.add_argument("--purpose", required=True)
                command.add_argument("--prompt", required=True)
            else:
                command.add_argument("image", type=Path)
                command.add_argument("--tool", default="OpenAI ImageGen")
        elif name == "build":
            command.add_argument("--preview", type=int)
            command.add_argument("--workers", type=int)
            command.add_argument("--size", default="1920x1080")
            command.add_argument("--clean", action="store_true")
    args = cli.parse_args()
    try:
        args.handler(args)
    except (KeyError, OSError, ValueError) as error:
        cli.exit(1, f"filmstudio: {error}\n")


if __name__ == "__main__":
    main()
