import shutil
import zipfile
from pathlib import Path, PurePosixPath
from uuid import uuid4

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


class StorageValidationError(ValueError):
    pass


def user_root(config, user) -> Path:
    return Path(config["STORAGE_ROOT"]) / "users" / user.public_id


def user_current_site_dir(config, user) -> Path:
    return user_root(config, user) / "site" / "current"


def user_incoming_dir(config, user) -> Path:
    return user_root(config, user) / "incoming"


def prepare_user_dirs(config, user) -> None:
    user_incoming_dir(config, user).mkdir(parents=True, exist_ok=True)
    user_current_site_dir(config, user).parent.mkdir(parents=True, exist_ok=True)


def site_storage_path(user) -> str:
    return f"users/{user.public_id}/site/current"


def has_published_content(config, user) -> bool:
    current_dir = user_current_site_dir(config, user)
    return current_dir.exists() and (current_dir / "index.html").exists()


def delete_published_site(config, user) -> None:
    current_dir = user_current_site_dir(config, user)
    if current_dir.exists():
        shutil.rmtree(current_dir)


def calculate_storage_usage(config, user) -> int:
    current_dir = user_current_site_dir(config, user)
    if not current_dir.exists():
        return 0

    total = 0
    for path in current_dir.rglob("*"):
        if path.is_file():
            total += path.stat().st_size
    return total


def _is_allowed_file(name: str, allowed_extensions: set[str]) -> bool:
    suffix = Path(name).suffix.lower()
    return bool(suffix and suffix in allowed_extensions and suffix != ".zip")


def _validate_tree(staging_dir: Path, allowed_extensions: set[str], max_total_bytes: int) -> dict:
    total_bytes = 0
    file_count = 0
    root_index = staging_dir / "index.html"

    if not root_index.exists() or not root_index.is_file():
        raise StorageValidationError("The site must contain index.html at the archive root.")

    for path in staging_dir.rglob("*"):
        if path.is_symlink():
            raise StorageValidationError("Symbolic links are not allowed.")
        if path.is_file():
            relative_name = path.relative_to(staging_dir).as_posix()
            if not _is_allowed_file(relative_name, allowed_extensions):
                raise StorageValidationError(f"Blocked file type: {relative_name}")
            file_count += 1
            total_bytes += path.stat().st_size
            if total_bytes > max_total_bytes:
                raise StorageValidationError("The extracted site exceeds the total storage limit.")

    return {"bytes": total_bytes, "files": file_count}


def _extract_zip_to_staging(archive_path: Path, staging_dir: Path, allowed_extensions: set[str], max_total_bytes: int) -> dict:
    total_bytes = 0
    file_count = 0
    root_index_found = False

    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        if not members:
            raise StorageValidationError("The ZIP archive is empty.")
        if len(members) > 2000:
            raise StorageValidationError("The ZIP archive contains too many files.")

        for info in members:
            raw_name = info.filename.replace("\\", "/")
            if not raw_name or raw_name.startswith("/") or raw_name.startswith("../"):
                raise StorageValidationError("The ZIP archive contains an invalid path.")

            path = PurePosixPath(raw_name)
            if any(part == ".." for part in path.parts):
                raise StorageValidationError("The ZIP archive contains path traversal entries.")
            if path.parts and path.parts[0] == "__MACOSX":
                continue

            if info.is_dir():
                (staging_dir / path).mkdir(parents=True, exist_ok=True)
                continue

            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise StorageValidationError("Symbolic links are not allowed in archives.")

            if not _is_allowed_file(path.name, allowed_extensions):
                raise StorageValidationError(f"Blocked file type: {path.as_posix()}")

            total_bytes += info.file_size
            file_count += 1
            if total_bytes > max_total_bytes:
                raise StorageValidationError("The extracted site exceeds the total storage limit.")

            if len(path.parts) == 1 and path.name.lower() == "index.html":
                root_index_found = True

            target_path = staging_dir.joinpath(*path.parts)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target_path.open("wb") as target:
                shutil.copyfileobj(source, target)

    if not root_index_found:
        raise StorageValidationError("ZIP uploads must include index.html at the archive root.")

    return {"bytes": total_bytes, "files": file_count}


def store_site_upload(config, user, uploaded_file: FileStorage) -> dict:
    if not uploaded_file or not uploaded_file.filename:
        raise StorageValidationError("Choose an index.html file or a ZIP archive.")

    prepare_user_dirs(config, user)

    incoming_dir = user_incoming_dir(config, user)
    staging_dir = user_current_site_dir(config, user).parent / f"staging-{uuid4().hex}"
    current_dir = user_current_site_dir(config, user)
    previous_dir = current_dir.parent / "previous"

    allowed_extensions = config["ALLOWED_EXTENSIONS"]
    sanitized_name = secure_filename(uploaded_file.filename) or "upload"
    suffix = Path(sanitized_name).suffix.lower()
    temp_upload = incoming_dir / f"{uuid4().hex}-{sanitized_name}"

    staging_dir.mkdir(parents=True, exist_ok=True)
    uploaded_file.save(temp_upload)

    try:
        if temp_upload.stat().st_size > config["MAX_UPLOAD_BYTES"]:
            raise StorageValidationError("The uploaded file exceeds the MAX_UPLOAD_MB limit.")

        if suffix == ".zip":
            result = _extract_zip_to_staging(
                archive_path=temp_upload,
                staging_dir=staging_dir,
                allowed_extensions=allowed_extensions,
                max_total_bytes=config["MAX_TOTAL_BYTES_PER_USER"],
            )
        else:
            if sanitized_name.lower() != "index.html":
                raise StorageValidationError("Single-file uploads must be named index.html.")
            if not _is_allowed_file(sanitized_name, allowed_extensions):
                raise StorageValidationError("That file type is not allowed.")
            destination = staging_dir / "index.html"
            shutil.copy2(temp_upload, destination)
            result = _validate_tree(staging_dir, allowed_extensions, config["MAX_TOTAL_BYTES_PER_USER"])

        _validate_tree(staging_dir, allowed_extensions, config["MAX_TOTAL_BYTES_PER_USER"])

        if previous_dir.exists():
            shutil.rmtree(previous_dir)
        if current_dir.exists():
            current_dir.rename(previous_dir)
        staging_dir.rename(current_dir)
        if previous_dir.exists():
            shutil.rmtree(previous_dir)

        return {
            "uploaded_filename": sanitized_name,
            "content_bytes": result["bytes"],
            "storage_path": site_storage_path(user),
        }
    finally:
        if temp_upload.exists():
            temp_upload.unlink()
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
