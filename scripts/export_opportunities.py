"""Export a PostgreSQL opportunity snapshot outside the web service."""
import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import psycopg


def export_opportunities(output: Path):
    database_url = os.environ["DATABASE_URL"]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with psycopg.connect(database_url) as conn, conn.cursor() as cursor:
            with NamedTemporaryFile(dir=output.parent, delete=False) as destination:
                temp_path = Path(destination.name)
                with cursor.copy("""
                    COPY (
                        SELECT opportunity_id, company_name, title, employment_type,
                               experience_level, skills_required, department, category,
                               location, workplace_type, posted_on, career_page_url,
                               apply_url, job_description
                        FROM opportunities ORDER BY opportunity_id
                    ) TO STDOUT WITH (FORMAT CSV, HEADER)
                """) as copy:
                    for block in copy:
                        destination.write(block)
        temp_path.replace(output)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export_opportunities(parser.parse_args().output)
