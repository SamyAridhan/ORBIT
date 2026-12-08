"""Split a cosmic-ray session into batches that each fit inside a time limit, and
merge their results back (gate Stage 0; docs_modules/15 Section 4, step 6).

  python -I tools/cr_batch.py split SESSION.sqlite N OUTDIR
      Writes OUTDIR/batch-1.sqlite ... batch-N.sqlite. Each holds every job's
      mutation spec but only its share of the *pending* jobs as work items, so
      `cosmic-ray exec` on it runs just that share. Jobs are dealt round-robin in a
      fixed order, so the split is reproducible.
  python -I tools/cr_batch.py merge SESSION.sqlite BATCH.sqlite [BATCH.sqlite ...]
      Copies every result found in the batches into SESSION.

Run each batch in its own copy of the source tree: cosmic-ray edits files in place.
"""
import pathlib
import shutil
import sqlite3
import sys

cmd = sys.argv[1]
if cmd == "split":
    session, n, outdir = pathlib.Path(sys.argv[2]), int(sys.argv[3]), pathlib.Path(sys.argv[4])
    outdir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(session)
    pending = [r[0] for r in db.execute(
        """select w.job_id from work_items w left join work_results r using(job_id)
           where r.job_id is null order by w.job_id""")]
    db.close()
    for i in range(n):
        mine = set(pending[i::n])
        out = outdir / f"batch-{i + 1}.sqlite"
        shutil.copyfile(session, out)
        b = sqlite3.connect(out)
        others = [(j,) for j in pending if j not in mine]
        b.executemany("delete from work_items where job_id = ?", others)
        b.commit()
        left = b.execute("""select count(*) from work_items w left join work_results r using(job_id)
                            where r.job_id is null""").fetchone()[0]
        b.close()
        print(f"{out}: {left} pending jobs")
elif cmd == "merge":
    session = sqlite3.connect(sys.argv[2])
    cols = "worker_outcome, output, test_outcome, diff, job_id"
    added = 0
    for path in sys.argv[3:]:
        b = sqlite3.connect(path)
        for row in b.execute(f"select {cols} from work_results"):
            if not session.execute("select 1 from work_results where job_id = ?", (row[-1],)).fetchone():
                session.execute(f"insert into work_results ({cols}) values (?, ?, ?, ?, ?)", row)
                added += 1
        b.close()
    session.commit()
    print(f"merged {added} new results into {sys.argv[2]}")
else:
    sys.exit(__doc__)
