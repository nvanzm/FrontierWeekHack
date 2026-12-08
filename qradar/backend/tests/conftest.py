import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture(scope="session")
def offline_run():
    """One offline run with the demo error; records the payloads and the claims the post-check receives."""
    from fakes import RecordingRunner

    import qradar_core as T
    from qradar_core import pipeline

    runner, post_check_claims = RecordingRunner(), []
    original = T.validate_advice

    def recording_validate_advice(ctx, advice, claims):
        post_check_claims.append(len(claims))
        return original(ctx, advice, claims)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(T, "validate_advice", recording_validate_advice)
        report = pipeline.run_qradar(runner=runner, data_mode="mock", inject_error=True, save=False)
    return SimpleNamespace(runner=runner, report=report, post_check_claims=post_check_claims)
