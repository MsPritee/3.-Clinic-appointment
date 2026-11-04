#!/usrτέλεια.sh
# ClinicFlow - Quick Setup Script
#
# This script sets up the ClinicFlow application with PostgreSQL database.
# It handles database initialization, testing, and basic verification.
#
# Usage: ./setup.sh
#
# The script performs the following steps:
# 1. Checks for PostgreSQL installation
# 2. Sets up PostgreSQL database
# 3. Creates required databases and users
# 4. Tests database connections
# 5. Provides clear instructions for next steps

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print info messages
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

# Function to print success messages
print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# Function to print warning messages
print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Function to print error messages
print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root or with sudo
if [ "$(id -u)" = "0" ]; then
    print_error "This script should NOT be run as root or with sudo."
    print_info "Please run this script as a regular user."
    exit 1
fi

# Check if PostgreSQL is installed
if ! command -v psql &> /dev/null; then
    print_error "PostgreSQL client is not installed."
    print_info "Please install PostgreSQL first:"
    echo "  Ubuntu/Debian: sudo apt-get update && sudo apt-get install postgresql postgresql-contrib"
    echo "  CentOS/RHEL: sudo yum install postgresql-server postgresql-devel"
    echo "  macOS: brew install postgresql"
    exit 1
fi

# Get PostgreSQL data directory (usually /var/lib/postgresql/17/main on Ubuntu/Debian)
if [ -d "/var/lib/postgresql/17/main" ]; then
    PG_DATA_DIR="/var/lib/postgresql/17/main"
elif [ -d "/var/lib/pgsql/data" ]; then
    PG_DATA_DIR="/var/lib/pgsql/data"
elif [ -d "$HOME/.postgresql" ]; then
    PG_DATA_DIR="$HOME/.postgresql"
else
    # Try to find PostgreSQL data directory
    PG_DATA_DIR=$(psql -c "SHOW data_directory;" postgres 2>/dev
        echo "Unable to determine PostgreSQL data directory."
        print_info "Please specify the data directory (e.g., /var/lib/postgresql/17/main):"
        read -p "Data Directory: " PG_DATA_DIR
    fi
fi

# Check if PostgreSQL is running
if pg_isready -q; then
    print_success "PostgreSQL is already running."
else
    print_info "PostgreSQL is not running. Starting PostgreSQL..."
    
    # Try to start PostgreSQL based on the distribution
    if command -v systemctl &> /dev/null; then
        sudo systemctl start postgresql
    elif command -v service &> /dev/null; then
        sudo service postgresql start
    else
        print_error "Cannot start PostgreSQL automatically."
        print_info "Please start PostgreSQL manually and try again."
        exit 1
    fi
    
    # Wait for PostgreSQL to start
    for i in {1..10}; do
        if pg_isready -q; then
            print_success "PostgreSQL started successfully."
            break
        fi
        sleep 1
    done
    
    if ! pg_isready -q; then
        print_error "Failed to start PostgreSQL."
        exit 1
    fi
fi

print_info "PostgreSQL status:"
psql -c "SELECT version();" | head -n 1

# Create the clinicflow database and user
print_info "Setting up clinicflow database and user..."

# Create the clinicflow database
psql -c "DROP DATABASE IF EXISTS clinicflow;"
psql -c "CREATE DATABASE clinicflow OWNER clinicflow;"

# Create the clinicflow_test database (for testing)
psql -c "DROP DATABASE IF EXISTS clinicflow_test;"
psql -c "CREATE DATABASE clinicflow_test OWNER clinicflow;"

# Grant privileges
psql -c "GRANT ALL PRIVILEGES ON DATABASE clinicflow TO clinicflow;"
psql -c "GRANT ALL PRIVILEGES ON DATABASE clinicflow_test TO clinicflow;"

# Test database connections
print_info "Testing database connections..."

# Test clinicflow database
if psql -d clinicflow -c "SELECT 1;" > /dev/null 2>&1; then
    print_success "✅ clinicflow database is accessible."
else
    print_error "❌ Cannot access clinicflow database."
    exit 1
fi

# Test clinicflow_test database
if psql -d clinicflow_test -c "SELECT 1;" > /dev/null 2>&1; then
    print_success "✅ clinicflow_test database is accessible."
else
    print_error "❌ Cannot access clinicflow_test database."
    exit 1
fi

# Show database status
print_info "Database setup completed:"
psql -c "SELECT datname, owner FROM pg_database WHERE datistemplate = false ORDER BY datname;"

print_info ""
print_success "🎉 ClinicFlow database setup is complete!"
print_info ""
print_info "Next Steps:"
print_info "1. Start the backend API:"
echo "   psql -d clinicflow -f backend/sql/create_tables.sql"  # If you have SQL setup scripts
print_info "   uvicorn app.main:app --host 0.0.0.0 --port 8000"
print_info ""
print_info "2. Start the frontend:"
print_info "   cd frontend && npm run dev"
print_info ""
print_info "3. Access the application:"
print_info "   http://localhost:5173 (frontend)"
print_info "   http://localhost:8000/api/v1/health (backend health check)"
print_info ""
print_info "4. Default Demo Accounts:"
print_info "   Sunrise Clinic (Asia/Kolkata, INR):"
print_info "     Reception: owner/reception@sunrise.demo / DemoPass123!"
print_info "     Patient: patient@sunrise.demo / DemoPass123!"
print_info ""
print_info "   Lakeside Clinic (Asia/Dubai, AED):"
print_info "     Owner: owner/lakeside.demo / DemoPass123!"
print_info "     Doctors: dr.hassan/lakeside.demo / DemoPass123!"
print_info "                    dr.aziz/lakeside.demo / DemoPass123!"
print_info ""
print_info "5. For development with Docker:"
print_info "   cd backend"
print_info "   docker-compose up -d"
print_info ""
print_info "Database files are located in: /var/lib/postgresql/17/main/"
print_info "Log files are available in: /var/log/postgresql/"
