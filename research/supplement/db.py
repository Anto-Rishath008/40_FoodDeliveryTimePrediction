"""Run only against a private, disposable local PostgreSQL cluster."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import psycopg


@contextmanager
def isolated(work):
    # No production DSN, no external listening interface, no reused data directory.
    work.mkdir(parents=True,exist_ok=True)
    path = os.environ.get("PGBIN") or (r"C:\Program Files\PostgreSQL\17\bin" if os.name=="nt" else "")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("PG")}
    def tool(name,*args,stdin=None):
        binary = shutil.which(name,path=path or None)
        if not binary:
            raise RuntimeError("Set PGBIN to the PostgreSQL 17 bin directory")
        with (Path(tmp)/"process.log").open("a") as log:
            answer = subprocess.run([binary,*args],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if answer.returncode:
            raise RuntimeError((Path(tmp)/"process.log").read_text(errors="replace")[-1500:])
    with tempfile.TemporaryDirectory(prefix="private-pg-",dir=work) as tmp:
        cluster = str(Path(tmp)/"cluster")
        secret = secrets.token_hex(28)
        pwfile = Path(tmp)/"pg.temp"
        pwfile.write_text(secret+"\n")
        tool("initdb","-D",cluster,"-U","auditor","--auth=scram-sha-256","--pwfile="+str(pwfile),
             "--encoding=UTF8","--locale=C")
        pwfile.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        options = f"-h 127.0.0.1 -p {port} -c shared_buffers=256MB -c jit=off"
        tool("pg_ctl","-D",cluster,"-l",str(Path(tmp)/"log"),"-o",options,"-w","start")
        try:
            params = dict(host="127.0.0.1",hostaddr="127.0.0.1",port=port,dbname="postgres",
                          user="auditor",password=secret,connect_timeout=5,sslmode="disable")
            with psycopg.connect(**params,autocommit=True) as conn:
                assert Path(conn.execute("SHOW data_directory").fetchone()[0]).resolve()==Path(cluster).resolve()
                conn.execute("SET TIME ZONE 'UTC'")
                yield conn,params
        finally:
            tool("pg_ctl","-D",cluster,"-m","fast","-w","stop")


if __name__=="__main__":
    with isolated(Path(__file__).resolve().parents[2]/".work") as (db,_):
        print(db.execute("SELECT version()").fetchone())
