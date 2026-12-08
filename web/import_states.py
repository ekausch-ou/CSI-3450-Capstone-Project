# ============================================================
#               US STATE & TERRITORY IMPORT
#
# Imports U.S. states and territories for use in the
# College Scorecard database.
# ============================================================

import psycopg2

from const import DB_CONFIG, STATES


# INSERT INTO state (state_name, state_code) VALUES (%s, %s)
# ON CONFLICT DO NOTHING
def import_states():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO state (state_name, state_code) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                STATES,
            )
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    import_states()