#!/usr/bin/env python3
"""
Upload RPM packages to Pulp with labels.

Usage: ./upload_rpms.py <rpm_directory> <pulp_labels>
Example: ./upload_rpms.py /path/to/rpms "environment=production,version=1.0"
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import os
import sys
import tomllib
from typing import Optional, Generator, Dict

import pulpcore.client.pulp_rpm as pulp_rpm_client
from pulpcore.client.pulpcore import Configuration
from pulpcore.client.pulp_rpm import ContentPackagesApi
from pulpcore.client.pulp_rpm.rest import ApiException as RpmApiException


def setup_logging() -> logging.Logger:
    """Configure logging to console."""
    log_formatter = logging.Formatter("%(message)s")
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)
    logger.addHandler(console_handler)

    return logger


logger = setup_logging()


def create_from_config_file(path: Optional[str] = None) -> Configuration:
    """
    Create a Pulp client from a standard configuration file that is
    used by the `pulp` CLI tool.
    """
    path = os.path.expanduser(path or "~/.config/pulp/cli.toml")
    with open(path, "rb") as fp:
        config = tomllib.load(fp)["cli"]
        configuration = Configuration()
        configuration.host = config["base_url"]
        configuration.username = config["username"]
        configuration.password = config["password"]
        configuration.domain = config["domain"]
        configuration.proxy = os.environ.get("HTTPS_PROXY")

    return configuration


def parse_labels(label_string: str) -> dict:
    """
    Parse label string into a dict.
    Format: "key1=value1,key2=value2"
    """
    labels = {}
    for pair in label_string.split(","):
        if "=" in pair:
            key, value = pair.split("=", 1)
            labels[key.strip()] = value.strip()
    return labels


def find_rpm_files(source_dir: str) -> Generator[str, None, None]:
    """Generator that yields RPM files from a directory."""
    for filename in os.listdir(source_dir):
        if filename.endswith(".rpm"):
            yield os.path.join(source_dir, filename)


def upload_rpm(client: pulp_rpm_client.ApiClient, filepath: str, labels: Dict[str, str]) -> Optional[dict]:
    """Upload a single RPM and set labels."""
    package_client = ContentPackagesApi(client)
    domain = client.configuration.domain

    filename = os.path.basename(filepath)
    file_size = os.path.getsize(filepath)
    logger.info(f"Uploading: {filename}")

    try:
        # Upload the RPM
        package = package_client.upload(file=filepath, pulp_domain=domain)
        logger.info(f"  ✓ Upload succeeded")

        # Set labels on the uploaded content
        pulp_href = package.pulp_href
        logger.info(f"  Setting labels on content: {pulp_href}")

        for key, value in labels.items():
            logger.info(f"    Setting label: {key}={value}")
            try:
                package_client.set_label(pulp_href, {"key": key, "value": value})
            except RpmApiException as e:
                logger.error(f"    ✗ Failed to set label: {key}={value}")
                logger.error(f"      {e}")
                return None

        logger.info(f"  ✓ Labels set successfully")
        return {"pulp_href": pulp_href, "filename": filename}
    except RpmApiException as e:
        logger.error(f"  ✗ Upload failed: {e.body}")
        return None


def main() -> None:
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <rpm_directory> <pulp_labels>")
        print(f"Example: {sys.argv[0]} /path/to/rpms 'environment=production,version=1.0'")
        sys.exit(1)

    rpm_dir, labels_arg = sys.argv[1:3]

    # Parse labels
    pulp_labels = parse_labels(labels_arg)
    if not pulp_labels:
        print("Error: No valid labels provided (expected format: 'key1=value1,key2=value2')")
        sys.exit(1)

    # Validate directory
    if not os.path.isdir(rpm_dir):
        print(f"Error: Directory '{rpm_dir}' does not exist")
        sys.exit(1)

    # Find RPM files
    rpm_files = list(find_rpm_files(rpm_dir))
    if not rpm_files:
        print(f"Error: No RPM files found in '{rpm_dir}'")
        sys.exit(1)

    print(f"Found {len(rpm_files)} RPM file(s) in '{rpm_dir}'")
    print(f"Uploading with labels: {pulp_labels}")
    print()

    # Create API client
    configuration = create_from_config_file()
    pulp_rpm_api_client = pulp_rpm_client.ApiClient(configuration)

    # Upload RPMs in parallel
    success_count = 0
    fail_count = 0

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = []
        for rpm_file in rpm_files:
            futures.append(executor.submit(upload_rpm, pulp_rpm_api_client, rpm_file, pulp_labels))

        for future in as_completed(futures):
            result = future.result()
            if result:
                success_count += 1
            else:
                fail_count += 1
            print()

    # Summary
    print("=" * 42)
    print("Upload Summary:")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {fail_count}")
    print(f"  Total: {len(rpm_files)}")
    print("=" * 42)

    if fail_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
