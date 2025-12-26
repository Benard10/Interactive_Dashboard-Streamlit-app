import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_connection_string = os.getenv("DB_CONNECTION_STRING")
DB_SCHEMA = os.getenv("DB_SCHEMA", "crawford")
LINE_TABLE = os.getenv('LINE_TABLE', 'line_data')

if not db_connection_string:
    print("DB_CONNECTION_STRING environment variable not set.")
else:
    try:
        conn = psycopg2.connect(db_connection_string)
        cur = conn.cursor()
        
        # Get the SRID from the first non-null geom
        cur.execute(f"""
            SELECT ST_SRID(geom)
            FROM {DB_SCHEMA}.{LINE_TABLE}
            WHERE geom IS NOT NULL
            LIMIT 1;
        """.format(DB_SCHEMA=DB_SCHEMA, LINE_TABLE=LINE_TABLE))
        srid_result = cur.fetchone()
        srid = srid_result[0] if srid_result else None

        if srid is None:
            print("No SRID found for line data. Is the geom column populated?")
        else:
            print(f"SRID: {srid}")

            # Get the extent of the geom column
            cur.execute(f"""
                SELECT ST_AsText(ST_Extent(geom))
                FROM {DB_SCHEMA}.{LINE_TABLE}
                WHERE geom IS NOT NULL;
            """.format(DB_SCHEMA=DB_SCHEMA, LINE_TABLE=LINE_TABLE))
            extent_result = cur.fetchone()
            extent_wkt = extent_result[0] if extent_result else None
            
            if extent_wkt:
                print(f"Extent (WKT): {extent_wkt}")
            else:
                print("No line data found or geom column is empty.")
            
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error connecting to database or querying extent/srid: {e}")