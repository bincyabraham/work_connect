# database.py
# Run this file ONCE to create the database and all tables
# Command: python database.py

import mysql.connector

def setup_database():
    # Step 1: Connect WITHOUT database (to create it)
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="root1234"
    )
    cursor = conn.cursor()

    # Step 2: Create database
    cursor.execute("CREATE DATABASE IF NOT EXISTS workconnect")
    print("✅ Database 'workconnect' created/verified")

    # Step 3: Switch to workconnect database
    cursor.execute("USE workconnect")

    # Step 4: Create users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id VARCHAR(255) PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role ENUM('company','customer','worker_job','worker_service') NOT NULL,
            company_name VARCHAR(255),
            description TEXT,
            location VARCHAR(255),
            skills TEXT,
            experience VARCHAR(100),
            resume VARCHAR(255),
            service_type VARCHAR(100),
            price VARCHAR(100),
            phone VARCHAR(30),
            rating FLOAT DEFAULT 0,
            rating_count INT DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    print("✅ Table 'users' created/verified")

    # Step 5: Create jobs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id VARCHAR(255),
            company_name VARCHAR(255),
            title VARCHAR(255) NOT NULL,
            skills TEXT,
            salary VARCHAR(100),
            location VARCHAR(255),
            description TEXT,
            posted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES users(id)
        )
    """)
    print("✅ Table 'jobs' created/verified")

    # Step 6: Create job_applications table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job_applications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            job_id INT,
            applicant_id VARCHAR(255),
            applicant_name VARCHAR(255),
            status VARCHAR(50) DEFAULT 'Pending',
            applied_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (job_id) REFERENCES jobs(id),
            FOREIGN KEY (applicant_id) REFERENCES users(id)
        )
    """)
    print("✅ Table 'job_applications' created/verified")

    # Step 7: Create services table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INT AUTO_INCREMENT PRIMARY KEY,
            worker_id VARCHAR(255),
            worker_name VARCHAR(255),
            service_type VARCHAR(100),
            experience VARCHAR(100),
            price VARCHAR(100),
            phone VARCHAR(30),
            rating FLOAT DEFAULT 0,
            rating_count INT DEFAULT 0,
            FOREIGN KEY (worker_id) REFERENCES users(id)
        )
    """)
    print("✅ Table 'services' created/verified")

    # Step 8: Create service_ratings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS service_ratings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            worker_id VARCHAR(255),
            customer_name VARCHAR(255),
            rating INT,
            feedback TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (worker_id) REFERENCES users(id)
        )
    """)
    print("✅ Table 'service_ratings' created/verified")

    conn.commit()
    cursor.close()
    conn.close()
    print("\n🎉 Database setup complete! You can now run app.py")

if __name__ == "__main__":
    setup_database()