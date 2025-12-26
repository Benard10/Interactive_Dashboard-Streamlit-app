import pandas as pd
import geopandas as gpd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os
import streamlit as st
from utils import extract_names_from_email # Import the utility function

load_dotenv()

# --- PostgreSQL Connection ---
DB_SCHEMA = os.getenv('DB_SCHEMA', 'Project_one') # Default to 'Project_one' if not set
POINT_TABLE = os.getenv('DB_POINT_TABLE', 'point_data')
LINE_TABLE = os.getenv('DB_LINE_TABLE', 'line_data')
POLYGON_TABLE = os.getenv('DB_POLYGON_TABLE', 'polygon')
engine = create_engine(os.getenv('DB_CONNECTION_STRING'))

# Function to get the latest timestamp from the database
@st.cache_data # No TTL, always get latest timestamp
def get_latest_db_timestamp():
    query = """
        SELECT MAX(created_at) FROM (
            SELECT created_at FROM {schema}.{point_table}
            UNION ALL
            SELECT created_at FROM {schema}.{line_table}
            UNION ALL
            SELECT created_at FROM {schema}.{polygon_table}
        ) as all_features;
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(query)).scalar()
                return result
            except:
                trans.rollback()
                raise

def get_total_features_count(layer='All', sub_layer='All'):
    base_query = """
        SELECT COUNT(*) FROM (
            SELECT feature_type, created_at, '{point_table}' as table_source FROM {schema}.{point_table}
            UNION ALL
            SELECT feature_type, created_at, '{line_table}' as table_source FROM {schema}.{line_table}
            UNION ALL
            SELECT feature_type, created_at, '{polygon_table}' as table_source FROM {schema}.{polygon_table}
        ) as all_features WHERE 1=1
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)
    
    layer_filter = ""
    if layer != 'All':
        # Adjust layer name to match table_source values in the database
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    final_query = base_query + layer_filter + sub_layer_filter
    
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(final_query)).scalar()
                return result if result is not None else 0
            except:
                trans.rollback()
                raise

def get_mappers_today_count(layer='All', sub_layer='All'):
    base_query = """
        SELECT created_by FROM (
            SELECT created_by, created_at, feature_type, '{point_table}' as table_source FROM {schema}.{point_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{line_table}' as table_source FROM {schema}.{line_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{polygon_table}' as table_source FROM {schema}.{polygon_table}
        ) as all_features WHERE DATE(created_at) = CURRENT_DATE
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)

    layer_filter = ""
    if layer != 'All':
        # Adjust layer name to match table_source values in the database
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    final_query = base_query + layer_filter + sub_layer_filter

    final_query = f"SELECT COUNT(DISTINCT created_by) FROM ({final_query}) as mappers"

    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(final_query)).scalar()
                return result if result is not None else 0
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_feature_types():
    query = """
        SELECT DISTINCT feature_type FROM (
            SELECT feature_type FROM {schema}.{point_table}
            UNION ALL
            SELECT feature_type FROM {schema}.{line_table}
            UNION ALL
            SELECT feature_type FROM {schema}.{polygon_table}
        ) as all_features;
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(query)).fetchall()
                return [row[0] for row in result]
            except:
                trans.rollback()
                raise

def get_top_mappers_today(layer='All', sub_layer='All'):
    base_query = """
        SELECT created_by, COUNT(*) as feature_count
        FROM (
            SELECT created_by, created_at, feature_type, '{point_table}' as table_source FROM {schema}.{point_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{line_table}' as table_source FROM {schema}.{line_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{polygon_table}' as table_source FROM {schema}.{polygon_table}
        ) as all_features
        WHERE DATE(created_at) = CURRENT_DATE
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)

    layer_filter = ""
    if layer != 'All':
        # Adjust layer name to match table_source values in the database
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    final_query = base_query + layer_filter + sub_layer_filter + " GROUP BY created_by ORDER BY feature_count DESC"

    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(final_query)).fetchall()
                return result
            except:
                trans.rollback()
                raise

def get_features_today_vs_yesterday(layer='All', sub_layer='All'):
    tables_to_query = []
    if layer == 'All':
        tables_to_query = [POINT_TABLE, LINE_TABLE, POLYGON_TABLE]
    else:
        table_name = layer.lower()
        if table_name == 'point':
            tables_to_query.append(POINT_TABLE)
        elif table_name == 'line':
            tables_to_query.append(LINE_TABLE)
        else:
            tables_to_query.append(POLYGON_TABLE)

    union_parts = []
    for table in tables_to_query:
        union_parts.append(f"SELECT created_at, feature_type FROM {DB_SCHEMA}.{table}")
    
    unioned_query = " UNION ALL ".join(union_parts)

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f"WHERE feature_type = '{sub_layer}'"

    final_query = f'''
        SELECT
            COUNT(CASE WHEN DATE(created_at) = CURRENT_DATE THEN 1 END) as today_count,
            COUNT(CASE WHEN DATE(created_at) = CURRENT_DATE - 1 THEN 1 END) as yesterday_count
        FROM
            ({unioned_query}) as all_features
        {sub_layer_filter}
    '''

    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(final_query)).first()
    
                if result:
                    today_count = result.today_count
                    yesterday_count = result.yesterday_count
                else:
                    today_count = 0
                    yesterday_count = 0
    
                return {'today': today_count, 'yesterday': yesterday_count}
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_daily_mapper_performance(layer='All', sub_layer='All'):
    base_query = """
        SELECT
            created_by,
            DATE(created_at) as mapping_date,
            COUNT(*) as daily_feature_count
        FROM (
            SELECT created_by, created_at, feature_type, '{point_table}' as table_source FROM {schema}.{point_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{line_table}' as table_source FROM {schema}.{line_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{polygon_table}' as table_source FROM {schema}.{polygon_table}
        ) as all_features
        WHERE 1=1
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)

    layer_filter = ""
    if layer != 'All':
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    final_query = base_query + layer_filter + sub_layer_filter + " GROUP BY created_by, DATE(created_at) ORDER BY created_by, mapping_date;"
    
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                df = pd.read_sql(final_query, connection)
                return df
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_mapper_vertex_analysis(sub_layer='All', excluded_mappers=None):
    
    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f"AND feature_type = '{sub_layer}'"

    excluded_mappers_filter = ""
    if excluded_mappers:
        # Assuming excluded_mappers is a list of strings like ['name1', 'name2']
        # Convert to SQL-compatible string: ('name1', 'name2')
        mapper_names_sql = ", ".join([f"'{name}'" for name in excluded_mappers])
        excluded_mappers_filter = f"AND created_by NOT IN ({mapper_names_sql})"
        excluded_mappers_filter = f"AND created_by NOT IN ({mapper_names_sql})"

    sql_query = f"""
    WITH line_features AS (
        SELECT
            created_by,
            geom,
            feature_type,
            ST_Length(geom) AS line_length
        FROM {DB_SCHEMA}.{LINE_TABLE}
        WHERE geom IS NOT NULL
        {sub_layer_filter}
        {excluded_mappers_filter}
    ),
    line_vertices AS (
        SELECT
            (ST_DumpPoints(l.geom)).geom AS vertex_geom,
            l.created_by
        FROM line_features l
    ),
    cumulative_vertices_per_mapper AS (
        SELECT
            created_by AS mapper_id,
            COUNT(vertex_geom) AS cumulative_vertices
        FROM line_vertices
        GROUP BY created_by
    ),
    mapper_lengths AS (
        SELECT
            created_by as mapper_id,
            SUM(line_length) / 1000 AS total_distance_km -- Convert to km
        FROM line_features
        GROUP BY created_by
    )
    SELECT
        cv.mapper_id,
        cv.cumulative_vertices,
        COALESCE(l.total_distance_km, 0) AS total_distance_km
    FROM cumulative_vertices_per_mapper cv
    LEFT JOIN mapper_lengths l ON cv.mapper_id = l.mapper_id
    ORDER BY cumulative_vertices DESC;
    """
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                df = pd.read_sql(sql_query, connection)
                return df
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_average_features_per_mapper(layer='All', sub_layer='All'):
    base_query = """
        SELECT created_by, COUNT(*) as feature_count
        FROM (
            SELECT created_by, created_at, feature_type, '{point_table}' as table_source FROM {schema}.{point_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{line_table}' as table_source FROM {schema}.{line_table}
            UNION ALL
            SELECT created_by, created_at, feature_type, '{polygon_table}' as table_source FROM {schema}.{polygon_table}
        ) as all_features
        WHERE 1=1
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)

    layer_filter = ""
    if layer != 'All':
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    # Query for today's average
    query_today = base_query + layer_filter + sub_layer_filter + " AND DATE(created_at) = CURRENT_DATE GROUP BY created_by"
    # Query for overall average
    query_overall = base_query + layer_filter + sub_layer_filter + " GROUP BY created_by"

    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                df_today = pd.read_sql(query_today, connection)
                avg_today = df_today['feature_count'].mean() if not df_today.empty else 0

                df_overall = pd.read_sql(query_overall, connection)
                avg_overall = df_overall['feature_count'].mean() if not df_overall.empty else 0

                return {'today': avg_today, 'overall': avg_overall}
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_average_vertices_per_line_feature(sub_layer='All'):
    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f"AND feature_type = '{sub_layer}'"

    sql_query = f"""
    WITH line_features AS (
        SELECT
            geom,
            feature_type
        FROM {DB_SCHEMA}.{LINE_TABLE}
        WHERE geom IS NOT NULL
        {sub_layer_filter}
    ),
    line_vertices AS (
        SELECT
            (ST_DumpPoints(l.geom)).geom AS vertex_geom
        FROM line_features l
    )
    SELECT
        COUNT(vertex_geom) AS total_vertices,
        (SELECT COUNT(*) FROM line_features) AS total_line_features
    FROM line_vertices;
    """.format(DB_SCHEMA=DB_SCHEMA, LINE_TABLE=LINE_TABLE)
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(sql_query)).first()
                if result and result.total_line_features > 0:
                    return result.total_vertices / result.total_line_features
                return 0
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_vertices_per_sqkm_and_total_line_length(sub_layer='All'):
    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f"AND feature_type = '{sub_layer}'"

    sql_query = f"""
    WITH line_features_filtered AS (
        SELECT
            ST_SetSRID(geom, 32636) AS geom,
            feature_type
        FROM {DB_SCHEMA}.{LINE_TABLE}
        WHERE geom IS NOT NULL
        {sub_layer_filter}
    ),
    all_line_vertices AS (
        SELECT
            (ST_DumpPoints(l.geom)).geom AS vertex_geom
        FROM line_features_filtered l
    ),
    total_vertices_count AS (
        SELECT COUNT(vertex_geom) AS total_vertices FROM all_line_vertices
    ),
    line_geometry_stats AS (
        SELECT
            ST_Area(ST_Extent(geom)) AS bounding_box_area_sqm,
            SUM(ST_Length(geom)) AS total_line_length_m
        FROM line_features_filtered
    )
    SELECT
        COALESCE(tvc.total_vertices, 0) AS total_vertices,
        COALESCE(lgs.bounding_box_area_sqm, 0) AS bounding_box_area_sqm,
        COALESCE(lgs.total_line_length_m, 0) AS total_line_length_m
    FROM total_vertices_count tvc, line_geometry_stats lgs;
    """.format(DB_SCHEMA=DB_SCHEMA, LINE_TABLE=LINE_TABLE)
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                result = connection.execute(text(sql_query)).first()
                
                total_vertices = result.total_vertices
                bounding_box_area_sqm = result.bounding_box_area_sqm
                total_line_length_m = result.total_line_length_m

                vertices_per_sqkm = 0
                if bounding_box_area_sqm > 0:
                    # Convert square meters to square kilometers
                    bounding_box_area_sqkm = bounding_box_area_sqm / 1_000_000
                    vertices_per_sqkm = total_vertices / bounding_box_area_sqkm
                
                total_line_length_km = total_line_length_m / 1_000 # Convert meters to kilometers

                return {
                    'vertices_per_sqkm': vertices_per_sqkm,
                    'total_line_length_km': total_line_length_km
                }
            except Exception as e:
                trans.rollback()
                st.error(f"Error calculating vertices per sqkm and total line length: {e}")
                return {
                    'vertices_per_sqkm': 0,
                    'total_line_length_km': 0
                }

@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_features_per_hour_day_trend(layer='All', sub_layer='All'):
    base_query = """
        SELECT
            DATE_TRUNC('hour', created_at) as hour_of_day,
            DATE(created_at) as date_of_creation,
            COUNT(*) as feature_count
        FROM (
            SELECT created_at, feature_type, '{point_table}' as table_source FROM {schema}.{point_table} WHERE created_at IS NOT NULL
            UNION ALL
            SELECT created_at, feature_type, '{line_table}' as table_source FROM {schema}.{line_table} WHERE created_at IS NOT NULL
            UNION ALL
            SELECT created_at, feature_type, '{polygon_table}' as table_source FROM {schema}.{polygon_table} WHERE created_at IS NOT NULL
        ) as all_features
        WHERE 1=1
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)

    layer_filter = ""
    if layer != 'All':
        if layer.lower() == 'point':
            layer_filter = f" AND table_source = '{POINT_TABLE}'"
        elif layer.lower() == 'line':
            layer_filter = f" AND table_source = '{LINE_TABLE}'"
        elif layer.lower() == 'polygon':
            layer_filter = f" AND table_source = '{POLYGON_TABLE}'"

    sub_layer_filter = ""
    if sub_layer != 'All':
        sub_layer_filter = f" AND feature_type = '{sub_layer}'"

    final_query = base_query + layer_filter + sub_layer_filter + " GROUP BY DATE_TRUNC('hour', created_at), DATE(created_at) ORDER BY date_of_creation, hour_of_day;"

    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                df = pd.read_sql(final_query, connection)
                return df
            except:
                trans.rollback()
                raise


@st.cache_data(ttl=1800) # Cache for 30 minutes
def get_features_per_day_by_mapper(start_date):
    query = """
        SELECT
            DATE(created_at) as date,
            created_by,
            COUNT(*) as feature_count
        FROM (
            SELECT created_at, created_by FROM {schema}.{point_table}
            UNION ALL
            SELECT created_at, created_by FROM {schema}.{line_table}
            UNION ALL
            SELECT created_at, created_by FROM {schema}.{polygon_table}
        ) as all_features
        WHERE created_at >= :start_date
        GROUP BY DATE(created_at), created_by
        ORDER BY date, created_by;
    """.format(schema=DB_SCHEMA, point_table=POINT_TABLE, line_table=LINE_TABLE, polygon_table=POLYGON_TABLE)
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                df = pd.read_sql(text(query), connection, params={'start_date': start_date})
                return df
            except:
                trans.rollback()
                raise



@st.cache_data(ttl=1800)
def get_features_by_layer(layer_name):
    """
    Fetches all features (id and geom) for a specific layer.

    Args:
        layer_name (str): The name of the table to query (e.g., 'point_data', 'line_data', 'polygon').

    Returns:
        geopandas.GeoDataFrame: A GeoDataFrame containing the features for the specified layer.
    """
    valid_tables = [POINT_TABLE, LINE_TABLE, POLYGON_TABLE]
    if layer_name not in valid_tables:
        raise ValueError(f"Invalid layer name. Must be one of {valid_tables}.")

    query = f"""
        SELECT
            id,
            geom
        FROM {DB_SCHEMA}.{layer_name}
        WHERE geom IS NOT NULL;
    """
    with engine.connect() as connection:
        with connection.begin() as trans:
            try:
                gdf = gpd.read_postgis(query, connection, geom_col='geom')
                return gdf
            except:
                trans.rollback()
                raise

@st.cache_data(ttl=1800)
def get_unique_filter_values(layer):
    """
    Fetches unique feature_type values for a given layer.

    Args:
        layer (str): The layer to get filter values for ('Points', 'Lines', 'Polygons').

    Returns:
        list: A list of unique feature_type strings.
    """
    table_map = {
        'Points': POINT_TABLE,
        'Lines': LINE_TABLE,
        'Polygons': POLYGON_TABLE
    }
    table_name = table_map.get(layer)

    if not table_name:
        return []

    query = text(f"SELECT DISTINCT feature_type FROM {DB_SCHEMA}.{table_name} ORDER BY feature_type;")

    with engine.connect() as connection:
        with connection.begin():
            result = connection.execute(query).fetchall()
            return [row[0] for row in result if row[0]]

@st.cache_data(ttl=1800)
def load_layer(layer='All', date_from=None, date_to=None, sub_filters=None):
    """
    Loads data for a specific layer or all layers, with optional date and feature type filters.
    """
    params = {}
    
    table_map = {
        'Points': POINT_TABLE,
        'Lines': LINE_TABLE,
        'Polygons': POLYGON_TABLE
    }

    queries = []
    if layer == 'All':
        layers_to_query = table_map.values()
    elif layer in table_map:
        layers_to_query = [table_map[layer]]
    else:
        return gpd.GeoDataFrame() # Return empty GeoDataFrame if layer is invalid

    for table_name in layers_to_query:
        queries.append(f"""
            SELECT project_number, created_by, created_at, feature_type, '{table_name}' as table_source, geom
            FROM {DB_SCHEMA}.{table_name}
        """)

    base_query = " UNION ALL ".join(queries)
    
    where_clauses = []

    if date_from:
        where_clauses.append("created_at >= :date_from")
        params['date_from'] = date_from

    if date_to:
        where_clauses.append("created_at <= :date_to")
        params['date_to'] = date_to

    if sub_filters:
        where_clauses.append("feature_type IN :sub_filters")
        params['sub_filters'] = sub_filters

    if where_clauses:
        base_query += " WHERE " + " AND ".join(where_clauses)

    final_query = base_query + " ORDER BY created_at DESC;"

    try:
        with engine.connect() as connection:
            # Use read_postgis to correctly handle geometry columns
            gdf = gpd.read_postgis(text(final_query), connection, geom_col='geom', params=params)
            # Ensure created_at is in a consistent timezone-naive format for pandas operations
            if 'created_at' in gdf.columns and gdf['created_at'].dt.tz is not None:
                gdf['created_at'] = gdf['created_at'].dt.tz_localize(None)
            return gdf
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return gpd.GeoDataFrame() # Return empty GeoDataFrame on error
