"""File serving routes for artifacts download."""

import logging
import mimetypes
import zipfile
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

from backend.config import FILES_DIR
from backend.models.events import ArtifactInfo, ArtifactPackageInfo

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/files", tags=["files"])

# MIME type mappings
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".csv": "text/csv",
    ".html": "text/html",
}

# File type categories
FILE_CATEGORIES = {
    "reports": "report",
    "charts": "chart",
    "data": "data",
    "research_notes": "research_note",
    "artifacts": "artifact_package",
}

# Artifact package directory
ARTIFACTS_DIR = FILES_DIR / "artifacts"


def get_mime_type(file_path: Path) -> str:
    """Get MIME type for a file."""
    suffix = file_path.suffix.lower()
    return MIME_TYPES.get(suffix, "application/octet-stream")


def scan_artifacts(
    session_id: Optional[str] = None,
    file_types: Optional[List[str]] = None,
    since: Optional[datetime] = None
) -> List[ArtifactInfo]:
    """
    Scan the files directory for artifacts.

    Args:
        session_id: Optional session ID to filter by (future use)
        file_types: Optional list of types to include (report, chart, data, research_note)
        since: Optional datetime to filter files created after

    Returns:
        List of ArtifactInfo objects
    """
    artifacts = []

    for subdir, category in FILE_CATEGORIES.items():
        dir_path = FILES_DIR / subdir
        if not dir_path.exists():
            continue

        # Skip if file_types filter doesn't include this category
        if file_types and category not in file_types:
            continue

        for file_path in dir_path.iterdir():
            if file_path.is_file():
                # Get file stats
                stat = file_path.stat()
                created_at = datetime.fromtimestamp(stat.st_mtime)

                # Filter by time if specified
                if since and created_at < since:
                    continue

                # Build artifact info
                relative_path = f"{subdir}/{file_path.name}"
                artifact = ArtifactInfo(
                    filename=file_path.name,
                    file_type=category,
                    file_path=relative_path,
                    download_url=f"/api/files/download/{relative_path}",
                    size_bytes=stat.st_size,
                    created_at=created_at.isoformat(),
                    mime_type=get_mime_type(file_path),
                )
                artifacts.append(artifact)

    # Sort by creation time, newest first
    artifacts.sort(key=lambda x: x.created_at, reverse=True)

    return artifacts


def find_primary_report(artifacts: List[ArtifactInfo]) -> Optional[ArtifactInfo]:
    """Find the primary report from a list of artifacts."""
    reports = [a for a in artifacts if a.file_type == "report"]
    if reports:
        # Return the newest report
        return reports[0]
    return None


def create_artifact_package(
    session_id: Optional[str] = None,
    since: Optional[datetime] = None,
    package_name: Optional[str] = None,
) -> Optional[ArtifactPackageInfo]:
    """
    Create a zip package containing report and static resources (charts, data).

    Args:
        session_id: Optional session ID for naming
        since: Optional datetime to filter files created after
        package_name: Optional custom package name

    Returns:
        ArtifactPackageInfo with package details, or None if no artifacts found
    """
    # Scan for artifacts (reports and charts)
    artifacts = scan_artifacts(since=since)

    if not artifacts:
        logger.info("No artifacts found to package")
        return None

    # Filter to include only reports and charts (the main deliverables)
    package_artifacts = [
        a for a in artifacts
        if a.file_type in ("report", "chart", "data")
    ]

    if not package_artifacts:
        logger.info("No reports or charts found to package")
        return None

    # Generate package name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if package_name:
        zip_filename = f"{package_name}.zip"
    elif session_id:
        zip_filename = f"research_artifacts_{session_id}_{timestamp}.zip"
    else:
        zip_filename = f"research_artifacts_{timestamp}.zip"

    zip_path = ARTIFACTS_DIR / zip_filename

    # Ensure artifacts directory exists
    ARTIFACTS_DIR.mkdir(exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            files_added = []

            for artifact in package_artifacts:
                # Get the actual file path
                file_path = FILES_DIR / artifact.file_path

                if file_path.exists() and file_path.is_file():
                    # Organize files in zip by type
                    if artifact.file_type == "report":
                        arcname = f"reports/{artifact.filename}"
                    elif artifact.file_type == "chart":
                        arcname = f"charts/{artifact.filename}"
                    elif artifact.file_type == "data":
                        arcname = f"data/{artifact.filename}"
                    else:
                        arcname = artifact.filename

                    zipf.write(file_path, arcname)
                    files_added.append(artifact.filename)
                    logger.info(f"📦 Added to package: {arcname}")

        # Get package file info
        stat = zip_path.stat()

        # Find primary report for reference
        primary_report = find_primary_report(package_artifacts)

        package_info = ArtifactPackageInfo(
            filename=zip_filename,
            file_path=f"artifacts/{zip_filename}",
            download_url=f"/api/files/download/artifacts/{zip_filename}",
            size_bytes=stat.st_size,
            created_at=datetime.now().isoformat(),
            included_files=files_added,
            report_count=len([a for a in package_artifacts if a.file_type == "report"]),
            chart_count=len([a for a in package_artifacts if a.file_type == "chart"]),
            data_count=len([a for a in package_artifacts if a.file_type == "data"]),
            primary_report_name=primary_report.filename if primary_report else None,
        )

        logger.info(f"📦 Created artifact package: {zip_filename} ({len(files_added)} files, {stat.st_size} bytes)")

        return package_info

    except Exception as e:
        logger.exception(f"Failed to create artifact package: {e}")
        # Clean up partial file if exists
        if zip_path.exists():
            zip_path.unlink()
        return None


@router.get("/list")
async def list_artifacts(
    file_type: Optional[str] = Query(None, description="Filter by type: report, chart, data, research_note"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of files to return"),
):
    """
    List all available artifacts.

    Returns a list of files available for download, organized by type.
    """
    file_types = [file_type] if file_type else None
    artifacts = scan_artifacts(file_types=file_types)

    # Apply limit
    artifacts = artifacts[:limit]

    return {
        "artifacts": [a.model_dump() for a in artifacts],
        "total_count": len(artifacts),
        "primary_report": find_primary_report(artifacts).model_dump() if find_primary_report(artifacts) else None,
    }


@router.get("/download/{file_type}/{filename}")
async def download_file(file_type: str, filename: str):
    """
    Download a specific file.

    Args:
        file_type: One of: reports, charts, data, research_notes
        filename: The file name to download
    """
    # Validate file_type
    if file_type not in FILE_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Must be one of: {list(FILE_CATEGORIES.keys())}"
        )

    # Build file path
    file_path = FILES_DIR / file_type / filename

    # Security check - ensure path is within FILES_DIR
    try:
        file_path = file_path.resolve()
        files_dir_resolved = FILES_DIR.resolve()
        if not str(file_path).startswith(str(files_dir_resolved)):
            raise HTTPException(status_code=403, detail="Access denied")
    except Exception:
        raise HTTPException(status_code=403, detail="Invalid path")

    # Check file exists
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    # Get MIME type
    mime_type = get_mime_type(file_path)

    logger.info(f"📥 Serving file: {file_type}/{filename} ({mime_type})")

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        }
    )


@router.get("/preview/{file_type}/{filename}")
async def preview_file(file_type: str, filename: str):
    """
    Preview a file inline (for images and text files).

    Unlike download, this serves the file for inline display.
    """
    # Validate file_type
    if file_type not in FILE_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Must be one of: {list(FILE_CATEGORIES.keys())}"
        )

    # Build file path
    file_path = FILES_DIR / file_type / filename

    # Security check
    try:
        file_path = file_path.resolve()
        files_dir_resolved = FILES_DIR.resolve()
        if not str(file_path).startswith(str(files_dir_resolved)):
            raise HTTPException(status_code=403, detail="Access denied")
    except Exception:
        raise HTTPException(status_code=403, detail="Invalid path")

    # Check file exists
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    # Get MIME type
    mime_type = get_mime_type(file_path)

    return FileResponse(
        path=file_path,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
        }
    )


@router.get("/recent")
async def get_recent_artifacts(
    minutes: int = Query(30, ge=1, le=1440, description="Get files from last N minutes"),
    file_type: Optional[str] = Query(None, description="Filter by type"),
):
    """
    Get recently created artifacts.

    Useful for getting artifacts created during a research session.
    """
    since = datetime.now().replace(microsecond=0)
    since = datetime.fromtimestamp(since.timestamp() - (minutes * 60))

    file_types = [file_type] if file_type else None
    artifacts = scan_artifacts(file_types=file_types, since=since)

    return {
        "artifacts": [a.model_dump() for a in artifacts],
        "total_count": len(artifacts),
        "since": since.isoformat(),
        "primary_report": find_primary_report(artifacts).model_dump() if find_primary_report(artifacts) else None,
    }


@router.post("/package")
async def create_package(
    minutes: int = Query(30, ge=1, le=1440, description="Package files from last N minutes"),
    package_name: Optional[str] = Query(None, description="Custom package name (without .zip extension)"),
    session_id: Optional[str] = Query(None, description="Session ID for naming"),
):
    """
    Create a zip package containing research artifacts (reports and charts).

    Returns package info with download URL.
    """
    since = datetime.now().replace(microsecond=0)
    since = datetime.fromtimestamp(since.timestamp() - (minutes * 60))

    package_info = create_artifact_package(
        session_id=session_id,
        since=since,
        package_name=package_name,
    )

    if not package_info:
        raise HTTPException(
            status_code=404,
            detail="No artifacts found to package. Make sure there are reports or charts created recently."
        )

    return {
        "package": package_info.model_dump(),
        "message": f"Package created with {len(package_info.included_files)} files",
    }


@router.get("/packages")
async def list_packages(
    limit: int = Query(20, ge=1, le=100, description="Maximum number of packages to return"),
):
    """
    List all available artifact packages (zip files).
    """
    packages = []

    if ARTIFACTS_DIR.exists():
        for file_path in ARTIFACTS_DIR.iterdir():
            if file_path.is_file() and file_path.suffix == ".zip":
                stat = file_path.stat()
                packages.append({
                    "filename": file_path.name,
                    "file_path": f"artifacts/{file_path.name}",
                    "download_url": f"/api/files/download/artifacts/{file_path.name}",
                    "size_bytes": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })

    # Sort by creation time, newest first
    packages.sort(key=lambda x: x["created_at"], reverse=True)

    return {
        "packages": packages[:limit],
        "total_count": len(packages),
    }


@router.delete("/packages/{filename}")
async def delete_package(filename: str):
    """
    Delete an artifact package.
    """
    if not filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Invalid package filename")

    file_path = ARTIFACTS_DIR / filename

    # Security check
    try:
        file_path = file_path.resolve()
        artifacts_dir_resolved = ARTIFACTS_DIR.resolve()
        if not str(file_path).startswith(str(artifacts_dir_resolved)):
            raise HTTPException(status_code=403, detail="Access denied")
    except Exception:
        raise HTTPException(status_code=403, detail="Invalid path")

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Package not found")

    file_path.unlink()
    logger.info(f"🗑️ Deleted package: {filename}")

    return {"message": f"Package {filename} deleted successfully"}
