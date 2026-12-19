import pandas as pd
import pytest

from sentinel.sample_data import MAX_SAMPLE_ROWS, generate_sample_dataset


def test_generates_deterministic_csv_inside_samples_dir(tmp_path):
    first = generate_sample_dataset(project_root=tmp_path, rows=12, output_name="first.csv")
    second = generate_sample_dataset(project_root=tmp_path, rows=12, output_name="second.csv")

    assert first.row_count == 12
    assert first.path.parent == tmp_path / "data" / "samples"
    pd.testing.assert_frame_equal(pd.read_csv(first.path), pd.read_csv(second.path))


def test_refuses_to_overwrite_existing_sample(tmp_path):
    result = generate_sample_dataset(project_root=tmp_path, rows=3, output_name="fixed.csv")
    before = result.path.read_bytes()
    with pytest.raises(FileExistsError, match="already exists"):
        generate_sample_dataset(project_root=tmp_path, rows=3, output_name="fixed.csv")
    assert result.path.read_bytes() == before


@pytest.mark.parametrize("rows", [0, -1, MAX_SAMPLE_ROWS + 1, True])
def test_rejects_invalid_sample_size(tmp_path, rows):
    with pytest.raises(ValueError, match="rows must be"):
        generate_sample_dataset(project_root=tmp_path, rows=rows)


@pytest.mark.parametrize("name", ["../escape.csv", "nested/file.csv", "data.json", ""])
def test_rejects_unsafe_sample_filename(tmp_path, name):
    with pytest.raises(ValueError, match="plain .csv filename"):
        generate_sample_dataset(project_root=tmp_path, output_name=name)
