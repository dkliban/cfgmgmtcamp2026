#!/bin/bash

# Script to create a Pulp RPM repository from content with specific labels
# Usage: ./add_rpms_using_labels.sh <repository_name> <label_selector>
# Example: ./add_rpms_using_labels.sh my-repo "environment~prod,reviewed"

set -u  # Exit on undefined variables

# Check arguments
if [ $# -ne 2 ]; then
    echo "Usage: $0 <repository_name> <label_selector>"
    echo "Example: $0 my-repo 'environment~prod,reviewed'"
    exit 1
fi

REPO_NAME="$1"
LABEL_SELECTOR="$2"

echo "=========================================="
echo "Repository: $REPO_NAME"
echo "Label Selector: $LABEL_SELECTOR"
echo "=========================================="
echo ""

# Step 1: Find RPM content with matching labels
echo "Step 1: Finding RPM content with labels..."
if ! content_output=$(pulp rpm content list --label-select="$LABEL_SELECTOR" 2>&1); then
    echo "Error: Failed to search for content with labels"
    echo "$content_output"
    exit 1
fi

# Extract pulp_hrefs from the output
content_hrefs=$(echo "$content_output" | grep -o '"pulp_href": "[^"]*"' | cut -d'"' -f4)

if [ -z "$content_hrefs" ]; then
    echo "No content found with labels: $LABEL_SELECTOR"
    exit 1
fi

# Count the content items
content_count=$(echo "$content_hrefs" | wc -l)
echo "Found $content_count RPM package(s) with matching labels"
echo ""

# Step 2: Check if repository exists, create if not
echo "Step 2: Checking if repository '$REPO_NAME' exists..."
if pulp rpm repository show --name "$REPO_NAME" > /dev/null 2>&1; then
    echo "Repository '$REPO_NAME' already exists"
else
    echo "Creating repository '$REPO_NAME' with autopublish enabled..."
    if ! pulp rpm repository create --name "$REPO_NAME" --autopublish; then
        echo "Error: Failed to create repository"
        exit 1
    fi
    echo "✓ Repository created successfully"
fi
echo ""

# Step 3: Add content to repository
echo "Step 3: Adding $content_count package(s) to repository..."

# Convert hrefs to JSON array format: [{"pulp_href": "href1"}, {"pulp_href": "href2"}, ...]
href_json=$(echo "$content_hrefs" | awk '{printf "{\"pulp_href\": \"%s\"},", $0}' | sed 's/,$//')
href_json="[$href_json]"

if pulp rpm repository content modify --repository "$REPO_NAME" --add-content "$href_json"; then
    echo "✓ Successfully added $content_count package(s) to repository"
else
    echo "Error: Failed to add content to repository"
    exit 1
fi
echo ""

# Step 4: Check if distribution exists, create if not
echo "Step 4: Checking if distribution '$REPO_NAME' exists..."
if pulp rpm distribution show --name "$REPO_NAME" > /dev/null 2>&1; then
    echo "Distribution '$REPO_NAME' already exists"
else
    echo "Creating distribution '$REPO_NAME' with base-path '$REPO_NAME'..."
    if ! pulp rpm distribution create --name "$REPO_NAME" --base-path "$REPO_NAME" --repository "$REPO_NAME"; then
        echo "Error: Failed to create distribution"
        exit 1
    fi
    echo "✓ Distribution created successfully"
fi
echo ""

# Step 5: Get distribution details
echo "=========================================="
echo "Summary:"
echo "  Repository: $REPO_NAME"
echo "  Content added: $content_count package(s)"
echo "  Distribution: $REPO_NAME"
echo "  Base path: $REPO_NAME"
echo "=========================================="
echo ""

# Show distribution URL
if dist_output=$(pulp rpm distribution show --name "$REPO_NAME" 2>&1); then
    base_url=$(echo "$dist_output" | grep -o '"base_url": "[^"]*"' | cut -d'"' -f4)
    if [ -n "$base_url" ]; then
        echo "Repository available at: $base_url"
    fi
fi
