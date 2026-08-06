from opencontext_connectors.registry import list_connector_manifests


def main() -> None:
    connector_ids = ", ".join(manifest.id for manifest in list_connector_manifests())
    print(f"OpenContext worker ready. Connectors: {connector_ids}")


if __name__ == "__main__":
    main()
