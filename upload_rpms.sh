#!/bin/bash

# Script to upload RPM packages to Pulp with labels
# Usage: ./upload_rpms.sh <directory> <pulp_labels>
# Example: ./upload_rpms.sh /path/to/rpms "key1=value1,key2=value2"

set -u  # Exit on undefined variables (but not on command errors - we handle those explicitly)

# Check arguments
if [ $# -ne 2 ]; then
    echo "Usage: $0 <rpm_directory> <pulp_labels>"
    echo "Example: $0 /path/to/rpms 'environment=production,version=1.0'"
    exit 1
fi

RPM_DIR="$1"
PULP_LABELS="$2"

# Validate directory exists
if [ ! -d "$RPM_DIR" ]; then
    echo "Error: Directory '$RPM_DIR' does not exist"
    exit 1
fi

# Find all RPM files
RPM_FILES=("$RPM_DIR"/*.rpm)

# Check if any RPM files found
if [ ! -e "${RPM_FILES[0]}" ]; then
    echo "Error: No RPM files found in '$RPM_DIR'"
    exit 1
fi

echo "Found ${#RPM_FILES[@]} RPM file(s) in '$RPM_DIR'"
echo "Uploading with labels: $PULP_LABELS"
echo ""

# Upload each RPM and set labels
success_count=0
fail_count=0

for rpm_file in "${RPM_FILES[@]}"; do
    echo "Uploading: $(basename "$rpm_file")"

    # Upload the RPM and capture the output
    if upload_output=$(pulp rpm content upload --file "$rpm_file" 2>&1); then
        echo "  ✓ Upload succeeded"

        # Extract the pulp_href from the output (JSON format)
        pulp_href=$(echo "$upload_output" | grep -o '"pulp_href": "[^"]*"' | cut -d'"' -f4)

        if [ -n "$pulp_href" ]; then
            echo "  Setting labels on content: $pulp_href"

            # Parse and set each label (format: "key1=value1,key2=value2")
            labels_failed=false
            IFS=',' read -ra LABEL_PAIRS <<< "$PULP_LABELS"
            for label_pair in "${LABEL_PAIRS[@]}"; do
                key=$(echo "$label_pair" | cut -d'=' -f1)
                value=$(echo "$label_pair" | cut -d'=' -f2)

                echo "    Setting label: $key=$value"
                if ! pulp rpm content label set --href "$pulp_href" --key "$key" --value "$value"; then
                    echo "    ✗ Failed to set label: $key=$value"
                    labels_failed=true
                fi
            done

            if [ "$labels_failed" = false ]; then
                echo "  ✓ All labels set successfully"
                ((success_count++))
            else
                echo "  ✗ Some labels failed"
                ((fail_count++))
            fi
        else
            echo "  ✗ Failed to extract content HREF from upload output"
            ((fail_count++))
        fi
    else
        echo "  ✗ Upload failed"
        ((fail_count++))
    fi
    echo ""
done

# Summary
echo "=========================================="
echo "Upload Summary:"
echo "  Successful: $success_count"
echo "  Failed: $fail_count"
echo "  Total: ${#RPM_FILES[@]}"
echo "=========================================="

if [ $fail_count -gt 0 ]; then
    exit 1
fi
