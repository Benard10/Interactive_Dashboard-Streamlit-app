import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from db_queries import get_daily_mapper_performance, get_mapper_vertex_analysis
from utils import extract_names_from_email
from datetime import datetime, timedelta

def create_placeholder_chart(message, height=450):
    fig = go.Figure()
    fig.update_layout(
        height=height,
        xaxis_visible=False,
        yaxis_visible=False,
        annotations=[
            {
                "text": message,
                "xref": "paper",
                "yref": "paper",
                "showarrow": False,
                "font": {"size": 16, "color": "gray"},
            }
        ],
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
    )
    return fig

def kpi_card(title, value, color, sub_value=None):
    sub_value_html = sub_value if sub_value else ""
    card_html = f'<div style="border: 1px solid #e6e6e6; border-top: 5px solid {color}; border-radius: 5px; padding: 5px; background-color: #ffffff;"><div style="font-size: 14px; font-weight: bold; color: #333333;">{title}</div><div style="padding: 5px 0px 0px 0px;"><h2 style="text-align: center; font-size: 24px; margin: 0; color: #333333;">{value}</h2>{sub_value_html}</div></div>'
    return card_html

def display_mapping_statistics(unfiltered_df, filtered_df, selected_layer, selected_sub_layer):
    

    # --- KPI Calculations ---
    today = datetime.today().date()
    yesterday = today - timedelta(days=1)

    # Filter data for today and yesterday
    today_df = filtered_df[filtered_df['created_at'].dt.date == today]
    yesterday_df = filtered_df[filtered_df['created_at'].dt.date == yesterday]

    # Total Features
    total_features = len(filtered_df)

    # Mappers Today
    mappers_today = today_df['mapper_name'].nunique()

    # Features Today vs Yesterday
    features_today_count = len(today_df)
    features_yesterday_count = len(yesterday_df)
    features_delta = features_today_count - features_yesterday_count

    # Cumulative Average
    if not filtered_df.empty:
        # Exclude 'Unknown' mapper for average calculation
        mapper_filtered_df = filtered_df[filtered_df['mapper_name'] != 'Unknown']
        if not mapper_filtered_df.empty:
            # Cumulative average for all time
            average_count = mapper_filtered_df.groupby("mapper_name").size().mean()
        else:
            average_count = 0
    else:
        average_count = 0

    # Top Mappers Today
    if not today_df.empty:
        top_mappers_today = today_df['mapper_name'].value_counts().reset_index()
        top_mappers_today.columns = ['mapper_name', 'count']
        top_mappers = list(top_mappers_today.itertuples(index=False, name=None))
    else:
        top_mappers = []

    


    if not filtered_df.empty:
        if selected_layer == 'Line' and 'road_length_meters' in filtered_df.columns:
            total_road_length = filtered_df['road_length_meters'].sum()
            st.metric("Total Road Length (meters)", f"{total_road_length:,.2f}")
    else:
        st.warning("No data found for the selected layer. Please ensure the data generation script is running and data exists in the tables.")

    return top_mappers

def display_charts(unfiltered_df, filtered_df, selected_layer, selected_sub_layer, top_mappers_data, vertex_analysis_df):
    # Create columns for Mapper Performance Chart and Daily Performance Table
    col_mapper_chart, _, col_daily_performance_table = st.columns([4, 0.1, 1]) # Adjust ratios as needed to stretch rightward

    with col_mapper_chart:
        # Features Created by Each Mapper (Mapper Performance Chart)
        if not filtered_df.empty:
            # Filter out 'Unknown' mapper names
            mapper_filtered_df = filtered_df[filtered_df['mapper_name'] != 'Unknown']
            if not mapper_filtered_df.empty: # Check if mapper_filtered_df is not empty after filtering
                creator_data = mapper_filtered_df.groupby(['created_by', 'mapper_name']).size().reset_index(name='count')
                if creator_data.empty:
                    # Create a dummy DataFrame for the chart to show axes
                    creator_data = pd.DataFrame({'mapper_name': ['No Data'], 'count': [0]})
                    fig_creator = px.bar(creator_data, x="mapper_name", y="count", title=f"No data to display for Features by Mapper/s in the {selected_layer} layer.", height=450)
                    fig_creator.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
                    st.plotly_chart(fig_creator, use_container_width=True)
                else:
                    # Sort by mapper name in ascending order
                    creator_data = creator_data.sort_values(by='mapper_name', ascending=True)
                    creator_data['mapper_name_with_count'] = creator_data.apply(lambda row: f"{row['mapper_name']} ({row['count']})", axis=1)
                    # Calculate the average for the chart from the filtered data
                    chart_average_count = creator_data['count'].mean()
                    fig_creator = px.bar(creator_data, x="mapper_name", y="count", title=f"Cumulative & Daily Averages ({selected_layer} Layer)", height=450, text='count')
                    max_count_creator = creator_data['count'].max()
                    fig_creator.update_yaxes(range=[0, max_count_creator * 1.1])
                    fig_creator.update_traces(texttemplate='%{y:,}', textposition='inside', textfont_color='black', showlegend=False, marker_color='rgb(122, 175, 223)')
                    fig_creator.add_hline(y=chart_average_count, line_dash="dot", line_color="magenta")
                    # Add a dummy trace for the overall average to appear in the legend
                    fig_creator.add_trace(
                        go.Scatter(
                            x=[None], y=[None], # Invisible trace
                            mode='lines',
                            line=dict(color='magenta', dash='dot'),
                            name='Cumulative Average'
                        )
                    )
                    fig_creator.update_layout(
                        showlegend=True, # Enable legend
                        legend=dict(
                            y=1.02, # Move legend above the chart
                            yanchor='bottom', # Anchor the bottom of the legend to the y coordinate
                            x=0.99, # Move legend to the right of the plot area
                            xanchor='right',
                            title_text='Key' # Set legend title to "Key"
                        )
                    )

                    # Get historical daily performance data
                    daily_performance_df = get_daily_mapper_performance(selected_layer, selected_sub_layer)
                    daily_performance_df['mapper_name'] = daily_performance_df['created_by'].apply(extract_names_from_email)

                    # Calculate individual daily averages
                    individual_daily_averages = {}
                    for mapper in creator_data['mapper_name'].unique():
                        mapper_daily_data = daily_performance_df[daily_performance_df['mapper_name'] == mapper]
                        if not mapper_daily_data.empty:
                            # Calculate average daily features for this mapper
                            individual_daily_averages[mapper] = mapper_daily_data['daily_feature_count'].mean()
                        else:
                            individual_daily_averages[mapper] = 0 # No historical data

                    # Collect data for the connecting line
                    line_x = []
                    line_y = []
                    for mapper in creator_data['mapper_name'].values: # Iterate through mappers currently displayed
                        if mapper in individual_daily_averages:
                            line_x.append(mapper)
                            line_y.append(individual_daily_averages[mapper])
                    
                    text_color_for_daily_avg = "yellow"

                    # Add a single trace for the connecting line and markers
                    if line_x: # Only add if there's data to plot
                        fig_creator.add_trace(
                            go.Scatter(
                                x=line_x,
                                y=line_y,
                                mode='lines+markers+text',
                                marker=dict(symbol='star', size=10, color='orange'),
                                line=dict(color='lime', width=2),
                                name='Individual Daily Averages', # A single name for the legend
                                text=[f'{int(y_val):,}' for y_val in line_y],
                                textposition='top center',
                                textfont=dict(color=text_color_for_daily_avg, family='Arial', size=14, weight='bold')
                            )
                        )
                    
                    # Initialize layout state for fig_creator if not present
                    if 'fig_creator_layout' not in st.session_state:
                        st.session_state.fig_creator_layout = {}

                    # Apply stored layout to the figure
                    if st.session_state.fig_creator_layout:
                        fig_creator.update_layout(st.session_state.fig_creator_layout)

                    st.plotly_chart(fig_creator, use_container_width=True, key='fig_creator_chart')
                    
                    # Store the current layout for persistence after chart interaction
                    if 'fig_creator_chart' in st.session_state and st.session_state.fig_creator_chart.get('relayout_data'):
                        st.session_state.fig_creator_layout = st.session_state.fig_creator_chart['relayout_data']
            else:
                # Create a dummy DataFrame for the chart to show axes when mapper_filtered_df is empty
                creator_data = pd.DataFrame({'mapper_name': ['No Data'], 'count': [0]})
                fig_creator = px.bar(creator_data, x="mapper_name", y="count", title=f"No mapper data to display after filtering out unknown entries for the {selected_layer} layer.", height=450)
                fig_creator.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
                st.plotly_chart(fig_creator, use_container_width=True)
        else:
            # Create a dummy DataFrame for the chart to show axes when filtered_df is empty
            creator_data = pd.DataFrame({'mapper_name': ['No Data'], 'count': [0]})
            fig_creator = px.bar(creator_data, x="mapper_name", y="count", title=f"No data to display for Features by Mapper/s in the {selected_layer} layer.", height=450)
            fig_creator.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
            st.plotly_chart(fig_creator, use_container_width=True)

    with col_daily_performance_table:
        st.markdown("**Daily Performance**")
        if top_mappers_data:
            # Convert top_mappers_data to DataFrame for Excel-like format
            df_top_mappers = pd.DataFrame(top_mappers_data, columns=['Mapper', 'Count'])
            df_top_mappers['Mapper'] = df_top_mappers['Mapper'].apply(extract_names_from_email)
            st.dataframe(df_top_mappers, use_container_width=True, hide_index=True)
        else:
            st.dataframe(pd.DataFrame({'Mapper': ['-'], 'Count': ['-']}), use_container_width=True, hide_index=True)

    # Create columns for Features by Type and Daily Cumulative Counts
    col_vertex_analysis, col_cumulative_counts = st.columns([1, 1])

    with col_vertex_analysis:
        # New section for Vertex Analysis Chart
        if not vertex_analysis_df.empty:
            # Add mapper_name column to vertex_analysis_df
            vertex_analysis_df['mapper_name'] = vertex_analysis_df['mapper_id'].apply(extract_names_from_email)

            fig_vertices = px.bar(
                vertex_analysis_df,
                x='mapper_name',
                y='cumulative_vertices',
                title="Cumulative Vertices and Total Distance by Mapper",
                height=500,
                text='cumulative_vertices',
                hover_data={'total_distance_km': ':.2f'}
            )
            fig_vertices.update_traces(
                texttemplate='%{y:,}', 
                textposition='outside',
                name='Cumulative Vertices',
                selector=dict(type='bar')
            )

            # Calculate total cumulative distance for the legend
            total_cumulative_distance_km = vertex_analysis_df['total_distance_km'].sum()

            # Add line for total distance
            fig_vertices.add_trace(
                go.Scatter(
                    x=vertex_analysis_df['mapper_name'],
                    y=vertex_analysis_df['total_distance_km'],
                    mode='lines+markers+text',
                    name=f'Total Distance (km) {total_cumulative_distance_km:,.2f}',
                    marker=dict(color='red', size=8),
                    line=dict(color='red', width=2, dash='dash'),
                    text=[f'{y_val:.2f}' for y_val in vertex_analysis_df['total_distance_km']],
                    textposition='bottom center',
                    yaxis='y2',
                )
            )
            is_dark_mode = st.get_option("theme.base") == "dark"
            text_color = "white" if is_dark_mode else "black"

            # The textfont color for the total distance trace should be set here if needed
            # For now, it's removed as it was a duplicate trace.
            # If you want to set the text color for the *first* trace, it should be done there.

            fig_vertices.update_layout(
                xaxis_title="Mapper Name", 
                yaxis_title="Cumulative Vertices", 
                legend_title_text='Key',
                margin=dict(t=50),
                yaxis2=dict(
                    title="Total Distance (km)",
                    overlaying="y",
                    side="right"
                ),
                showlegend=True, # Enable legend
                legend=dict(
                    y=1.02, # Move legend above the chart
                    yanchor='bottom', # Anchor the bottom of the legend to the y coordinate
                    x=0.99, # Move legend to the right of the plot area
                    xanchor='right',
                    title_text='Key' # Set legend title to "Key"
                )
            )
            st.plotly_chart(fig_vertices, use_container_width=True)
        else:
            # Create a dummy DataFrame for the chart to show axes
            dummy_df = pd.DataFrame({'mapper_name': ['No Data'], 'cumulative_vertices': [0], 'total_distance_km': [0]})
            fig_vertices = px.bar(
                dummy_df,
                x='mapper_name',
                y='cumulative_vertices',
                title="No vertex analysis data available.",
                height=500
            )
            fig_vertices.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
            st.plotly_chart(fig_vertices, use_container_width=True)

    with col_cumulative_counts:
        # Daily Cumulative Counts Chart
        if not filtered_df.empty:
            # Ensure 'created_at' is datetime and sort
            df_sorted = filtered_df.sort_values(by='created_at')
            # Group by date and count features
            daily_counts = df_sorted.groupby(df_sorted['created_at'].dt.date).size().reset_index(name='daily_count')
            daily_counts.columns = ['date', 'daily_count']
            daily_counts['date'] = pd.to_datetime(daily_counts['date'])
            # Filter to start from September 3rd, 2025
            start_date = pd.to_datetime('2025-09-03')
            daily_counts = daily_counts[daily_counts['date'] >= start_date]
            # Calculate cumulative sum
            # daily_counts['cumulative_count'] = daily_counts['daily_count'].cumsum()

            # Remove weekends from the chart if there is no data
            daily_counts['weekday'] = daily_counts['date'].dt.weekday
            daily_counts = daily_counts[~((daily_counts['weekday'] >= 5) & (daily_counts['daily_count'] == 0))]


            fig_cumulative = px.line(daily_counts, x='date', y='daily_count', title=f"Daily Features Count ({selected_layer} Layer)", markers=True, text='daily_count', line_shape='spline', render_mode='svg')
            fig_cumulative.update_traces(texttemplate='%{text}', textposition='top center')
            fig_cumulative.update_layout(
                xaxis_title="Date",
                yaxis_title="Daily Feature Count"
            )
            st.plotly_chart(fig_cumulative, use_container_width=True, key='fig_cumulative_chart')
        else:
            # Create a dummy DataFrame for the chart to show axes
            dummy_df = pd.DataFrame({'date': [datetime.now().date()], 'daily_count': [0]})
            fig_cumulative = px.line(dummy_df, x='date', y='daily_count', title=f"No data to display for Daily Features Count ({selected_layer} Layer)", markers=True)
            fig_cumulative.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
            st.plotly_chart(fig_cumulative, use_container_width=True)

    # New row for Cumulative Counts per Mapper
    col_cumulative_mapper_table, col_features_by_type = st.columns([1, 1])

    with col_cumulative_mapper_table:
        st.markdown("**Cumulative Counts per Mapper**")

        # Date Filtering for Cumulative Counts per Mapper table
        # Determine min_date_df
        if not filtered_df.empty and not pd.isna(filtered_df['created_at'].min()):
            min_date_df = filtered_df['created_at'].min().date()
        else:
            min_date_df = datetime.today().date() - timedelta(days=30)

        # Determine max_date_df
        if not filtered_df.empty and not pd.isna(filtered_df['created_at'].max()):
            max_date_df = filtered_df['created_at'].max().date()
        else:
            max_date_df = datetime.today().date()

        # Ensure default start_date is not after max_date
        default_start_date_table = min_date_df

        # Set the date range for the table. Default to the full range of the available data.
        start_date_table = st.session_state.get('start_date_table', default_start_date_table)
        end_date_table = st.session_state.get('end_date_table', max_date_df)

        # Create columns for responsive date inputs
        date_col1, date_col2 = st.columns(2)

        with date_col1:
            new_start_date = st.date_input(
                "Start date",
                value=start_date_table,
                min_value=min_date_df,
                max_value=max_date_df,
                key='start_date_input_table'
            )

        with date_col2:
            new_end_date = st.date_input(
                "End date",
                value=end_date_table,
                min_value=min_date_df,
                max_value=max_date_df,
                key='end_date_input_table'
            )

        # Update session state if dates change
        if new_start_date != start_date_table:
            st.session_state.start_date_table = new_start_date
            st.rerun()
        if new_end_date != end_date_table:
            st.session_state.end_date_table = new_end_date
            st.rerun()

        # Ensure start_date is not after end_date
        if new_start_date > new_end_date:
            st.error("Error: End date must fall after start date.")
            # Optionally, reset end_date to start_date or handle as appropriate
            new_end_date = new_start_date

        # Apply date filter to the filtered_df for this table
        # Convert new_start_date and new_end_date to datetime objects for proper comparison
        start_datetime = datetime.combine(new_start_date, datetime.min.time())
        end_datetime = datetime.combine(new_end_date, datetime.max.time()) # Use max.time() to include the entire end day

        table_filtered_df = filtered_df[(filtered_df['created_at'] >= start_datetime) & (filtered_df['created_at'] <= end_datetime)]

        if not table_filtered_df.empty:
            # Calculate cumulative sum per mapper for the entire filtered period
            cumulative_mapper_counts = table_filtered_df.groupby('mapper_name').size().reset_index(name='Cumulative Count')
            cumulative_mapper_counts.columns = ['Mapper', 'Cumulative Count']
            
            # Display the cumulative counts per mapper table
            st.dataframe(cumulative_mapper_counts, use_container_width=True, hide_index=True)
        else:
            st.dataframe(pd.DataFrame({'Mapper': ['-'], 'Cumulative Count': ['-']}), use_container_width=True, hide_index=True)

    with col_features_by_type:
        # Features by Type (pushed down)
        if not filtered_df.empty:
            feature_counts = filtered_df['feature_type'].value_counts().reset_index()
            feature_counts.columns = ['feature_type', 'count']
            feature_counts = feature_counts.sort_values(by='count', ascending=False) # Sort by count descending
            feature_counts['feature_type_with_count'] = feature_counts.apply(lambda row: f"{row['feature_type']} ({row['count']})", axis=1)
            fig_type = px.bar(feature_counts, x='feature_type', y='count', title=f"Total Features per Type ({selected_layer} Layer)", color='feature_type_with_count', height=450, text='count')
            max_count_type = feature_counts['count'].max()
            fig_type.update_yaxes(range=[0, max_count_type * 1.1])
            fig_type.update_traces(texttemplate='%{text}', textposition='inside', textfont_color='black')
            fig_type.update_layout(
                legend_title_text='Feature type Count',
                legend=dict(
                    yanchor="top",
                    y=0.99,
                    xanchor="left",
                    x=1.01,
                    traceorder="reversed",
                )
            )
            
            # Initialize layout state for fig_type if not present
            if 'fig_type_layout' not in st.session_state:
                st.session_state.fig_type_layout = {}

            # Apply stored layout to the figure
            if st.session_state.fig_type_layout:
                fig_type.update_layout(st.session_state.fig_type_layout)

            st.plotly_chart(fig_type, use_container_width=True, key='fig_type_chart')
            
            # Store the current layout for persistence after chart interaction
            if 'fig_type_chart' in st.session_state and st.session_state.fig_type_chart.get('relayout_data'):
                st.session_state.fig_type_layout = st.session_state.fig_type_chart['relayout_data']
        else:
            # Create a dummy DataFrame for the chart to show axes
            dummy_df = pd.DataFrame({'feature_type': ['No Data'], 'count': [0]})
            fig_type = px.bar(dummy_df, x='feature_type', y='count', title=f"No data to display for Features by Type ({selected_layer} Layer)", height=450)
            fig_type.update_layout(yaxis_range=[0, 1]) # Set a small range for y-axis
            st.plotly_chart(fig_type, use_container_width=True)