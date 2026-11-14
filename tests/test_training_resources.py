import math
import pytest
from firesight.models.resources import estimate_training


def measurement():
    return dict(mode='image', samples_per_second=100, validation_probe_seconds=8,
                model_load_seconds=3, batch_size=2, peak_allocated_GPU_bytes=1000)


def test_cold_probe_is_not_scaled_per_validation_frame():
    counts = {'train': {'samples': 900}, 'validation': {'samples': 400}}
    result = estimate_training(measurement(), counts)
    assert result['point_estimate_GPU_hours'] == pytest.approx((20*(13+8)+3+60)/3600)
    assert result['suggested_wall_minutes'] == 30
    counts['validation']['samples'] += 100
    other = estimate_training(measurement(), counts)
    assert (other['point_estimate_GPU_hours']-result['point_estimate_GPU_hours'])*3600 == pytest.approx(20)


@pytest.mark.parametrize('rate', [0, -1, math.inf, math.nan])
def test_unusable_measurements_rejected(rate):
    r = measurement(); r['samples_per_second'] = rate
    with pytest.raises(ValueError):
        estimate_training(r, {'train': {'samples': 900}, 'validation': {'samples': 400}})
