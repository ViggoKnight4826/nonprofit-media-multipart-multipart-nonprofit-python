from nonprofit_media.infrai_client import InfraiClient


def main() -> None:
    InfraiClient().get_bucket("nonprofit-media")
    raise RuntimeError(
        "Refusing to create a multipart upload: the available Infrai capabilities "
        "provide no multipart abort or bucket delete operation for cleanup"
    )


if __name__ == "__main__":
    main()
