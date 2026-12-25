"""Local PostgreSQL with pgvector, without Docker or an installer: python -m app.dev_db

Data stays in PGDATA_DIR, by default .data/postgres. Ctrl+C stops it.
"""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

import pixeltable_pgserver
import psycopg

BIN = Path(pixeltable_pgserver.__file__).parent / "pginstall18" / "bin"
data = Path(os.environ.get("PGDATA_DIR", ".data/postgres")).resolve()

if __name__ == "__main__":
    fresh = not (data / "PG_VERSION").exists()
    if fresh:
        with TemporaryDirectory() as folder:
            password = Path(folder) / "password"
            password.write_text("oblivion")
            subprocess.run([BIN / "initdb", "-D", data, "-U", "oblivion", "--auth=scram-sha-256",  # noqa: S603
                            f"--pwfile={password}", "--encoding=UTF8", "--locale=C"],
                           check=True, stdout=subprocess.DEVNULL)
    server = subprocess.Popen([BIN / "postgres", "-D", data, "-p", "5433", "-c", "listen_addresses=localhost",  # noqa: S603
                               "-c", "unix_socket_directories="])
    try:
        while True:
            if server.poll() is not None:
                sys.exit("PostgreSQL stopped. Is another copy already using port 5433?")
            try:
                with psycopg.connect("host=localhost port=5433 user=oblivion password=oblivion dbname=postgres",
                                     autocommit=True) as db:
                    for name in ("oblivion", "oblivion_test"):
                        if not db.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone():
                            db.execute(f"CREATE DATABASE {name}")
                break
            except psycopg.OperationalError:
                sleep(0.3)
        print("PostgreSQL is ready on localhost:5433", flush=True)
        server.wait()
    except KeyboardInterrupt:
        server.wait()
