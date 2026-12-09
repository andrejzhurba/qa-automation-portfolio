import threading

import pytest

from qa_portfolio.telephony import create_server


@pytest.fixture
def live_server(tmp_path):
    db_path = tmp_path / "telephony.sqlite3"
    server = create_server(db_path)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield f"http://127.0.0.1:{server.server_port}", db_path
    server.shutdown()
    server.server_close()
    worker.join(timeout=3)
