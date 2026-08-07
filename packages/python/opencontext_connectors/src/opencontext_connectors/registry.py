from opencontext_connector_sdk import ConnectorManifest

from opencontext_connectors.crustdata.manifest import manifest as crustdata_manifest
from opencontext_connectors.linkedin.manifest import manifest as linkedin_manifest
from opencontext_connectors.reddit.manifest import manifest as reddit_manifest
from opencontext_connectors.x.manifest import manifest as x_manifest
from opencontext_connectors.youtube.manifest import manifest as youtube_manifest


def list_connector_manifests() -> list[ConnectorManifest]:
    return [
        youtube_manifest(),
        reddit_manifest(),
        x_manifest(),
        linkedin_manifest(),
        crustdata_manifest(),
    ]
