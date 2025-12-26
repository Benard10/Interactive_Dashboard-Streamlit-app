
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
        
        sql_query = f"""
        WITH extent_data AS (
            SELECT
                ST_SetSRID(ST_Extent(geom), 32636) AS total_extent,
                32636 AS srid
            FROM {DB_SCHEMA}.{LINE_TABLE}
            WHERE geom IS NOT NULL
        ),
        grid AS (
            SELECT
                (ST_SquareGrid(1000, total_extent)).*
            FROM extent_data
        ),
        line_vertices AS (
            SELECT
                (ST_DumpPoints(l.geom)).geom AS vertex_geom,
                l.created_by
            FROM {DB_SCHEMA}.{LINE_TABLE} l
            WHERE l.geom IS NOT NULL
        ),
        vertices_per_grid_mapper AS (
            SELECT
                ST_AsText(g.geom) AS grid_cell_wkt,
                lv.created_by AS mapper_id,
                COUNT(lv.vertex_geom) AS vertex_count_per_sq_km
            FROM grid g
            JOIN line_vertices lv ON ST_Contains(g.geom, lv.vertex_geom)
            GROUP BY ST_AsText(g.geom), lv.created_by
        )
        SELECT
            mapper_id,
            SUM(vertex_count_per_sq_km) AS cumulative_vertices,
            ROUND(SUM(vertex_count_per_sq_km) / COUNT(DISTINCT grid_cell_wkt)::numeric, 2) AS average_vertices_per_sq_km
        FROM vertices_per_grid_mapper
        GROUP BY mapper_id
        ORDER BY cumulative_vertices DESC;
        """.format(DB_SCHEMA=DB_SCHEMA, LINE_TABLE=LINE_TABLE)

        cur.execute(sql_query)
        results = cur.fetchall()
        
        if results:
            print("Cumulative and Average Vertices per Mapper:")
            print("| Mapper Name     | Cumulative Vertices | Average Vertices per Sq Km |")
            print("| :-------------- | :------------------ | :------------------------- |")
            for row in results:
                print(f"| {row[0]:<15} | {row[1]:<19} | {row[2]:<26} |")
        else:
            print("No cumulative or average vertex data found.")
            
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error connecting to database or executing query: {e}")
