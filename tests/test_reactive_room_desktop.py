"""No-download, headless checks of native wizard policy and installer paths."""
import sys
from pathlib import Path

from projection_mapping.reactive_room_desktop import (
    GIB, MODEL_ID, MODEL_REVISION, MODEL_FILES, PACKAGES,
    memory_budget_bytes, valid_model_dir, windows_job_memory_cap,
)


def test_memory_budget_reserves_two_gib_and_caps_at_eight():
    assert memory_budget_bytes(2 * GIB) == 0
    assert memory_budget_bytes(3 * GIB) == GIB
    assert memory_budget_bytes(6 * GIB) == 4 * GIB
    assert memory_budget_bytes(10 * GIB) == 8 * GIB
    assert memory_budget_bytes(64 * GIB) == 8 * GIB
    assert memory_budget_bytes(0) == 0


def test_model_is_pinned_and_safetensors_only():
    assert MODEL_ID == "depth-anything/Depth-Anything-V2-Small-hf"
    assert len(MODEL_REVISION) == 40
    assert set(MODEL_FILES) == {
        "config.json", "preprocessor_config.json", "model.safetensors"}
    assert all("pickle" not in name for name in MODEL_FILES)
    assert not any("torch" in spec for spec in PACKAGES)


def test_model_requires_all_files(tmp_path):
    assert not valid_model_dir(tmp_path)
    for name in MODEL_FILES:
        (tmp_path / name).write_bytes(b"x")
    assert valid_model_dir(tmp_path)
    (tmp_path / MODEL_FILES[0]).write_bytes(b"")
    assert not valid_model_dir(tmp_path)


def test_windows_job_api_not_called_on_other_platforms():
    if sys.platform != "win32":
        assert windows_job_memory_cap(123, 4 * GIB) is None


def test_worker_budget_and_camera_release_contract():
    root = Path(__file__).resolve().parents[1]
    worker = (root / "src/projection_mapping/reactive_room_worker.py").read_text()
    assert "monitor_ram" in worker
    assert "os._exit(72)" in worker
    assert "capture.release()" in worker
    assert "cv2.destroyAllWindows()" in worker
    launcher = (root / "src/projection_mapping/reactive_room_desktop.py").read_text()
    assert "creationflags=flags" in launcher
    assert "JOB_OBJECT_LIMIT_JOB_MEMORY" in launcher
    assert "CUDA_VISIBLE_DEVICES" in launcher
