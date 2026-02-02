#!/usr/bin/env python3
"""
Create a Pulp RPM repository from content with specific labels.

Usage: ./create_repo_from_labels.py <repository_name> <label_selector>
Example: ./create_repo_from_labels.py my-repo "environment=production,version=1.0"
"""

import os
import sys
import time
import tomllib
from typing import Optional

import pulpcore.client.pulpcore as pulpcore_client
import pulpcore.client.pulp_rpm as pulp_rpm_client

from pulpcore.client.pulpcore import Configuration, TasksApi
from pulpcore.client.pulp_rpm import (
    ContentPackagesApi,
    DistributionsRpmApi,
    RepositoriesRpmApi,
    RpmRpmDistribution,
    RpmRpmRepository,
    RepositoryAddRemoveContent,
)
from pulpcore.client.pulp_rpm.rest import ApiException as RpmApiException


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


def monitor_task(configuration: Configuration, task_href: str):
    """Wait for a task to complete."""
    pulpcore_api_client = pulpcore_client.ApiClient(configuration)
    task_client = TasksApi(pulpcore_api_client)
    print(f"  Waiting for task to complete...")
    while True:
        task = task_client.read(task_href)
        if task.state in ["completed", "cancelled", "failed"]:
            return task
        time.sleep(2)


def parse_label_selector(label_selector: str) -> dict:
    """
    Parse label selector string into a dict for API query.
    Format: "key1=value1,key2=value2"
    """
    labels = {}
    for pair in label_selector.split(","):
        if "=" in pair:
            key, value = pair.split("=", 1)
            labels[key.strip()] = value.strip()
    return labels


def find_content_by_labels(client: pulp_rpm_client.ApiClient, label_selector: str) -> list:
    """Find RPM content with matching labels."""
    package_client = ContentPackagesApi(client)
    domain = client.configuration.domain

    # Parse label selector into individual labels
    labels = parse_label_selector(label_selector)

    # Query content with labels
    # Note: pulp_label_select parameter format may vary
    content_list = package_client.list(
        pulp_label_select=label_selector,
        pulp_domain=domain,
        limit=1000
    )

    return content_list.results


def ensure_repository(client: pulp_rpm_client.ApiClient, name: str) -> RpmRpmRepository:
    """Create repository if it doesn't exist, or return existing."""
    repo_client = RepositoriesRpmApi(client)
    domain = client.configuration.domain

    try:
        # Try to create repository
        data = RpmRpmRepository(name=name, autopublish=True)
        repo = repo_client.create(data, pulp_domain=domain)
        print(f"✓ Repository '{name}' created successfully")
        return repo
    except RpmApiException as e:
        # Repository might already exist
        if "name" in e.body and "unique" in e.body:
            repo_list = repo_client.list(name=name, pulp_domain=domain)
            if repo_list.results:
                repo = repo_list.results[0]
                print(f"Repository '{name}' already exists")
                return repo
        raise e


def ensure_distribution(
    client: pulp_rpm_client.ApiClient,
    name: str,
    repo_href: str,
    base_path: str
) -> str:
    """Create distribution if it doesn't exist, or return existing."""
    distro_client = DistributionsRpmApi(client)
    domain = client.configuration.domain

    try:
        # Try to create distribution
        data = RpmRpmDistribution(name=name, repository=repo_href, base_path=base_path)
        distro_response = distro_client.create(data, pulp_domain=domain)
        task = monitor_task(client.configuration, distro_response.task)
        print(f"✓ Distribution '{name}' created successfully")
        return task.created_resources[0]
    except RpmApiException as e:
        # Distribution might already exist
        if "name" in e.body and "unique" in e.body:
            distro_list = distro_client.list(name=name, pulp_domain=domain)
            if distro_list.results:
                distro = distro_list.results[0]
                print(f"Distribution '{name}' already exists")
                return distro.pulp_href
        raise e


def add_packages_to_repository(
    client: pulp_rpm_client.ApiClient,
    repository: RpmRpmRepository,
    content_hrefs: list
):
    """Add packages to repository."""
    repo_client = RepositoriesRpmApi(client)

    # Build add_content_units list
    add_content = [content_href for content_href in content_hrefs]

    data = RepositoryAddRemoveContent(
        add_content_units=add_content,
        remove_content_units=None
    )

    response = repo_client.modify(
        rpm_rpm_repository_href=repository.pulp_href,
        repository_add_remove_content=data
    )

    task = monitor_task(client.configuration, response.task)

    if task.state == "failed":
        print(f"Error: Failed to add content to repository")
        print(f"  Task: {task.pulp_href}")
        print(f"  Error: {task.error}")
        return False
    elif task.state == "cancelled":
        print(f"Warning: Task was cancelled")
        return False

    return True


def main() -> None:
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <repository_name> <label_selector>")
        print(f"Example: {sys.argv[0]} my-repo 'environment=production,version=1.0'")
        sys.exit(1)

    repo_name, label_selector = sys.argv[1:3]

    print("=" * 42)
    print(f"Repository: {repo_name}")
    print(f"Label Selector: {label_selector}")
    print("=" * 42)
    print()

    # Create API client
    configuration = create_from_config_file()
    pulp_rpm_api_client = pulp_rpm_client.ApiClient(configuration)

    # Step 1: Find content with matching labels
    print("Step 1: Finding RPM content with labels...")
    try:
        content_list = find_content_by_labels(pulp_rpm_api_client, label_selector)
    except Exception as e:
        print(f"Error: Failed to search for content with labels")
        print(f"  {e}")
        sys.exit(1)

    if not content_list:
        print(f"No content found with labels: {label_selector}")
        sys.exit(1)

    content_count = len(content_list)
    content_hrefs = [pkg.pulp_href for pkg in content_list]
    print(f"Found {content_count} RPM package(s) with matching labels")
    print()

    # Step 2: Ensure repository exists
    print("Step 2: Checking if repository exists...")
    try:
        repo = ensure_repository(pulp_rpm_api_client, repo_name)
    except Exception as e:
        print(f"Error: Failed to create repository")
        print(f"  {e}")
        sys.exit(1)
    print()

    # Step 3: Add content to repository
    print(f"Step 3: Adding {content_count} package(s) to repository...")
    try:
        success = add_packages_to_repository(pulp_rpm_api_client, repo, content_hrefs)
        if not success:
            sys.exit(1)
        print(f"✓ Successfully added {content_count} package(s) to repository")
    except Exception as e:
        print(f"Error: Failed to add content to repository")
        print(f"  {e}")
        sys.exit(1)
    print()

    # Step 4: Ensure distribution exists
    print("Step 4: Checking if distribution exists...")
    try:
        dist_href = ensure_distribution(
            pulp_rpm_api_client,
            repo_name,
            repo.pulp_href,
            repo_name
        )
    except Exception as e:
        print(f"Error: Failed to create distribution")
        print(f"  {e}")
        sys.exit(1)
    print()

    # Summary
    print("=" * 42)
    print("Summary:")
    print(f"  Repository: {repo_name}")
    print(f"  Content added: {content_count} package(s)")
    print(f"  Distribution: {repo_name}")
    print(f"  Base path: {repo_name}")
    print("=" * 42)
    print()

    # Show distribution URL
    distro_client = DistributionsRpmApi(pulp_rpm_api_client)
    domain = pulp_rpm_api_client.configuration.domain
    distro_list = distro_client.list(name=repo_name, pulp_domain=domain)
    if distro_list.results:
        distro = distro_list.results[0]
        print(f"Repository available at: {distro.base_url}")


if __name__ == "__main__":
    main()
