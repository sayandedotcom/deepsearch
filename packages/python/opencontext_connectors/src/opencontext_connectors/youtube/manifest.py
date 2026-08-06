from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def manifest() -> ConnectorManifest:
    return ConnectorManifest(
        id="youtube",
        name="YouTube",
        category="videos_channels",
        description="Search videos and read channel, engagement, view, and subscriber metadata.",
        compliance_notes=(
            "Use the official YouTube Data API. Transcripts require owner authorization "
            "or licensed data."
        ),
        tools=[
            ConnectorTool(
                name="youtube_search_videos",
                description="Search public YouTube videos.",
                parameters=[
                    ConnectorToolParameter("query", "string", True, "Search query."),
                    ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
                ],
            ),
            ConnectorTool(
                name="youtube_get_video",
                description="Fetch video metadata and engagement counters.",
                parameters=[
                    ConnectorToolParameter("video_id", "string", True, "YouTube video id.")
                ],
            ),
            ConnectorTool(
                name="youtube_get_channel",
                description="Fetch channel metadata and subscriber counters where available.",
                parameters=[
                    ConnectorToolParameter("channel_id", "string", True, "YouTube channel id.")
                ],
            ),
        ],
    )
