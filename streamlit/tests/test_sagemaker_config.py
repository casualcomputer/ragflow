import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('sagemaker_backend', ROOT / 'scripts/sagemaker_backend.py')
studio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(studio)


def test_studio_profile_uses_shared_network_and_persistent_bind_mounts(tmp_path):
    config = studio.build_config(tmp_path)
    assert 'volumes' not in config and 'networks' not in config
    for service in config['services'].values():
        assert service['network_mode'] == 'sagemaker'
        assert 'ports' not in service and 'networks' not in service
        for mount in service.get('volumes', []):
            assert mount['type'] == 'bind'
            assert Path(mount['source']).is_absolute()
            assert Path(mount['source']).is_relative_to(tmp_path) or mount.get('read_only')
    ragflow = config['services']['ragflow-cpu']
    assert ragflow['environment']['RAGFLOW_HOST'] == '127.0.0.1'
    assert ragflow['environment']['CLICKHOUSE_TCP_PORT'] == '9900'
    assert config['services']['es01']['environment']['node.store.allow_mmap'] == 'false'
    assert 'ulimits' not in config['services']['es01']


def test_prepare_reuses_private_credentials_and_creates_data_directories(tmp_path):
    path = studio.prepare(tmp_path)
    initial = (tmp_path / '.env').read_bytes()
    assert (tmp_path / '.env').stat().st_mode & 0o777 == 0o600
    assert path.is_file() and (tmp_path / 'data/mysql_data').is_dir()
    studio.prepare(tmp_path)
    assert (tmp_path / '.env').read_bytes() == initial
