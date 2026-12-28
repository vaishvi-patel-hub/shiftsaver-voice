import streamlit as st

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardConfigurationError,
)
from shiftsaver_voice_api.dashboard.config import carecenter_timezone_from_env
from shiftsaver_voice_api.dashboard.views.call_offs import render_call_offs_view
from shiftsaver_voice_api.dashboard.views.cases import render_cases_view


def main() -> None:
    st.set_page_config(
        page_title="ShiftSaver Voice Operations",
        layout="wide",
    )
    st.title("ShiftSaver Voice Operations")

    try:
        timezone_name = carecenter_timezone_from_env()
        api_client = DashboardAPIClient.from_env()
    except DashboardConfigurationError:
        st.error("Dashboard configuration is incomplete or invalid.")
        return

    try:
        cases_tab, call_offs_tab = st.tabs(
            ["Coverage cases", "Confirmed call-offs"]
        )
        with cases_tab:
            render_cases_view(st, api_client, timezone_name)
        with call_offs_tab:
            render_call_offs_view(st, api_client, timezone_name)
    finally:
        api_client.close()


if __name__ == "__main__":
    main()
