"""Exercise an installed binary with a disposable home and no Git transport."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def verify(binary, expected):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        root = home / "root"
        env = {
            **os.environ,
            "HOME": tmp,
            "PROJECT_SHARED_ROOT": str(root),
            "GIT_ALLOW_PROTOCOL": "",
            "PYTHONNOUSERSITE": "1",
        }
        for key in ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME"):
            env.pop(key, None)

        def run(*args, status=0):
            result = subprocess.run(
                [binary, *args], cwd=home, env=env, capture_output=True, check=False
            )
            assert result.returncode == status, (args, result.stderr, result.stdout)
            if "--json" in args:
                data = json.loads(result.stdout)
                assert data["command"] == args[0] and data["schema_version"] == 1
                return data
            return result.stdout

        assert b"setup" in run("--help")
        assert run("--version").startswith(b"project ")
        assert run("spec") == expected
        assert (
            run("list", "--json", status=1)["findings"][0]["code"] == "root_unavailable"
        )
        assert not root.exists()
        root.mkdir()
        assert run("init", "demo", "--dry-run", "--json")["dry_run"]
        assert list(root.iterdir()) == []
        assert run("init", "demo", "--json")["projects"][0]["status"] == "ready"
        assert run("list", "--json")["projects"][0]["status"] == "present"
        output = home / "demo" / "output"
        output.rmdir()
        assert (
            run("setup", "demo", "--dry-run", "--json")["actions"][0]["status"]
            == "planned"
        )
        assert not output.exists()
        assert run("setup", "demo", "--json")["actions"][0]["status"] == "done"
        assert output.is_dir()
        test_file = output / "sample"
        test_file.write_text("disposable")
        assert (
            run("storage", "--all", "--json")["projects"][0]["storage"]["output_bytes"]
            > 0
        )
        assert not run(
            "clean", "demo", "--output", "--group", "sample", "--json", status=1
        )["actions"]
        old = time.time() - 8 * 86400
        os.utime(test_file, (old, old))
        preview = run("clean", "demo", "--output", "--group", "sample", "--json")
        assert preview["dry_run"] and preview["actions"][0]["kind"] == "trash"
        assert (
            test_file.read_text() == "disposable" and preview["projects"][0]["plan_id"]
        )
        test_file.unlink()
        assert run("doctor", "demo", "--json")["projects"][0]["status"] == "ready"
        assert (
            run("add", "demo", "example/app", "--optional", "--dry-run", "--json")[
                "actions"
            ][-1]["kind"]
            == "update"
        )
        assert (
            run("add", "demo", "example/app", "--optional", "--json")["projects"][0][
                "status"
            ]
            == "ready"
        )
        name = "gitlab.com/example/platform/service"
        run("add", "demo", name, "--optional", "--json")
        preview = run("setup", "demo", "--repo", "service", "--dry-run", "--json")
        assert any(
            a.get("repo") == name and a["status"] == "planned"
            for a in preview["actions"]
        )
        assert run("audit", "demo", "--json")["projects"][0]["status"] == "inventoried"
        recovery = run("recovery", "--all", "--offline", "--json")
        assert recovery["projects"][0]["status"] == "unknown"
        assert "upload_unknown" in {f["code"] for f in recovery["findings"]}
        assert not recovery["actions"]
        snapshot = run("portfolio", "--offline", "--json")
        assert not snapshot["actions"]
        peer = home / "portfolio.json"
        peer.write_text(json.dumps(snapshot))
        compared = run("portfolio", "--offline", "--against", peer, "--json")
        assert compared["projects"][0]["comparison"] == "matched"
        evidence = home / "reference.json"
        evidence.write_text(json.dumps(run("verify", "demo", "--json")))
        assert (
            run("report", "demo", "--against", evidence, "--json")["projects"][0][
                "status"
            ]
            == "matched"
        )
        (root / "demo/AGENTS.md").write_text("later")
        comparison = run("verify", "demo", "--against", evidence, "--json", status=1)
        assert {f["code"] for f in comparison["findings"]} == {
            "optional_missing",
            "file_mismatch",
        }
        assert (
            run("setup", "demo", "--repo", "bad", "--json", status=1)["projects"][0][
                "status"
            ]
            == "blocked"
        )
        assert run("setup", "--json", status=2)["findings"][0]["code"] == "usage"
        print(
            "Verified installed CLI, bundled specification and offline workspace commands."
        )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run the installation checks with Python assertions enabled.")
    verify(Path(sys.argv[1]).absolute(), Path(sys.argv[2]).read_bytes())
