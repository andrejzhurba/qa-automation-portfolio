import argparse

from .telephony import create_server

parser = argparse.ArgumentParser(description="Local QA telephony simulator")
parser.add_argument("--port", type=int, default=8000)
parser.add_argument("--db", default="data/demo.sqlite3")
args = parser.parse_args()
server = create_server(args.db, args.port)
print(f"Demo: http://127.0.0.1:{server.server_port}", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
finally:
    server.server_close()
