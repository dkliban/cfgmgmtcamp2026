# Pulp RPM Management Scripts

This repository contains scripts for uploading RPM packages to Pulp and creating repositories based on labels.

## Scripts

### Bash Scripts (using Pulp CLI)

#### `upload_rpms.sh`
Upload RPM packages to Pulp and set labels on them.

**Usage:**
```bash
./upload_rpms.sh <rpm_directory> <label_string>
```

**Example:**
```bash
./upload_rpms.sh /path/to/rpms "environment=production,version=1.0"
```

#### `add_rpms_using_labels.sh`
Create a repository and add RPM content with specific labels to it.

**Usage:**
```bash
./add_rpms_using_labels.sh <repository_name> <label_selector>
```

**Example:**
```bash
./add_rpms_using_labels.sh prod-repo "environment=production,reviewed"
```

### Python Scripts (using Pulp Python Client)

#### `upload_rpms.py`
Upload RPM packages to Pulp and set labels on them (Python version).

**Usage:**
```bash
./upload_rpms.py <rpm_directory> <label_string>
```

**Example:**
```bash
./upload_rpms.py /path/to/rpms "environment=production,version=1.0"
```

#### `create_repo_from_labels.py`
Create a repository and add RPM content with specific labels to it (Python version).

**Usage:**
```bash
./create_repo_from_labels.py <repository_name> <label_selector>
```

**Example:**
```bash
./create_repo_from_labels.py prod-repo "environment=production,version=1.0"
```

## Dependencies

### For Bash Scripts (`*.sh`)

**Required:**
- Pulp CLI installed and configured

**Installation:**
```bash
pip install pulp-cli pulp-cli-rpm
```

**Configuration:**
The Pulp CLI must be configured with your Pulp server details. Configuration file location: `~/.config/pulp/cli.toml`

Example configuration:
```toml
[cli]
base_url = "https://your-pulp-server.com"
username = "admin"
password = "your-password"
domain = "default"
```

Alternatively, if using certificate authentication:
```toml
[cli]
base_url = "https://your-pulp-server.com"
cert = "/path/to/client.crt"
key = "/path/to/client.key"
domain = "default"
```

### For Python Scripts (`*.py`)

**Required:**
- Python 3.10 or higher
- Pulp Python client libraries

**Installation:**

For Pulp systems **with domains enabled**:
```bash
pip install crc-pulpcore-client crc-pulp-rpm-client
```

For Pulp systems **without domains**:
```bash
pip install pulpcore-client pulp-rpm-client
```

**Configuration:**
The Python scripts read configuration from the same Pulp CLI config file: `~/.config/pulp/cli.toml`

The scripts support both username/password authentication and certificate-based authentication.

**Note:** The Python scripts are designed for Pulp systems with domains enabled and will use the domain specified in the configuration file. If your Pulp system does not have domains enabled, use the standard client packages and remove domain-related parameters from the scripts.

## Workflow Examples

### Uploading and Creating a Repository

1. **Upload RPMs with labels:**
   ```bash
   ./upload_rpms.sh ./my-rpms "environment=production,build_id=1234"
   ```

2. **Create repository from labeled content:**
   ```bash
   ./add_rpms_using_labels.sh prod-repo "environment=production,build_id=1234"
   ```

### Using Python Scripts

1. **Upload RPMs with labels (parallel uploads):**
   ```bash
   ./upload_rpms.py ./my-rpms "environment=staging,version=2.0"
   ```

2. **Create repository from labeled content:**
   ```bash
   ./create_repo_from_labels.py staging-repo "environment=staging,version=2.0"
   ```

## Label Selectors

Both bash and Python scripts support label selectors in the format:
```
key1=value1,key2=value2
```

For exact matching, use `=`:
- `environment=production` - matches content where environment label equals "production"

For pattern matching (Pulp CLI), use `~`:
- `environment~prod` - matches content where environment label contains "prod"

## Features

### Bash Scripts
- Fast and lightweight
- Uses Pulp CLI commands
- Suitable for CI/CD pipelines
- Sequential uploads

### Python Scripts
- Parallel uploads (10 workers) for better performance
- Direct API access
- More detailed error handling
- Better for large batch operations

## Notes

- All scripts create repositories with `autopublish` enabled
- Distributions are created with the same name and base_path as the repository
- RPM files must have `.rpm` extension to be detected
- Labels are case-sensitive
