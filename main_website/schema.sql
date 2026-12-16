CREATE DATABASE IF NOT EXISTS internship_management;
USE internship_management;

CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role ENUM('student','company','admin') NOT NULL DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_role (role),
    INDEX idx_users_created_at (created_at)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS company_profiles (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL UNIQUE,
    company_name VARCHAR(500) NOT NULL,
    contact_details VARCHAR(1000),
    company_email VARCHAR(255),
    website VARCHAR(1000),
    address TEXT,
    country VARCHAR(100) NULL,
    city VARCHAR(150) NULL,
    age TINYINT UNSIGNED NULL,
    address VARCHAR(1000) NULL,
    headline VARCHAR(300),
    summary TEXT,
    specialties LONGTEXT,
    linkedin_url VARCHAR(1000),
    github_url VARCHAR(1000),
    photo_filename VARCHAR(255),
    verification_status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
    verification_note VARCHAR(1000) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_company_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_company_name (company_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS internships (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    company_id INT UNSIGNED NOT NULL,
    title VARCHAR(500) NOT NULL,
    description LONGTEXT NOT NULL,
    skills LONGTEXT,
    location VARCHAR(500),
    duration VARCHAR(200),
    stipend VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_internship_company
        FOREIGN KEY (company_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_internships_company (company_id),
    INDEX idx_internships_location (location),
    INDEX idx_internships_created (created_at),
    INDEX idx_internships_title (title(100))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS applications (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    student_id INT UNSIGNED NOT NULL,
    internship_id BIGINT UNSIGNED NOT NULL,
    status ENUM('Viewed','Selected','Rejected','Pending') NOT NULL DEFAULT 'Pending',
    resume_filename VARCHAR(255) NULL,
    applied_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_application_student
        FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_application_internship
        FOREIGN KEY (internship_id) REFERENCES internships(id) ON DELETE CASCADE,
    UNIQUE KEY unique_application (student_id, internship_id),
    INDEX idx_applications_student (student_id),
    INDEX idx_applications_internship (internship_id),
    INDEX idx_applications_status (status),
    INDEX idx_applications_date (applied_date)
) ENGINE=InnoDB;

-- If you already created these tables with smaller VARCHAR sizes,
-- run the following ALTER statements once. They preserve existing rows:
ALTER TABLE users MODIFY name VARCHAR(255) NOT NULL;
ALTER TABLE users MODIFY password VARCHAR(255) NOT NULL;
ALTER TABLE company_profiles MODIFY company_name VARCHAR(500) NOT NULL;
ALTER TABLE company_profiles MODIFY contact_details VARCHAR(1000);
ALTER TABLE company_profiles MODIFY website VARCHAR(1000);
ALTER TABLE internships MODIFY title VARCHAR(500) NOT NULL;
ALTER TABLE internships MODIFY description LONGTEXT NOT NULL;
ALTER TABLE internships MODIFY skills LONGTEXT;
ALTER TABLE internships MODIFY location VARCHAR(500);
ALTER TABLE internships MODIFY duration VARCHAR(200);
ALTER TABLE internships MODIFY stipend VARCHAR(200);


CREATE TABLE IF NOT EXISTS student_profiles (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL UNIQUE,
    phone VARCHAR(50) NULL,
    education VARCHAR(500) NULL,
    country VARCHAR(100) NULL,
    city VARCHAR(150) NULL,
    age TINYINT UNSIGNED NULL,
    address VARCHAR(1000) NULL,
    headline VARCHAR(300) NULL,
    skills LONGTEXT NULL,
    summary TEXT NULL,
    work_history LONGTEXT NULL,
    linkedin_url VARCHAR(1000) NULL,
    github_url VARCHAR(1000) NULL,
    portfolio_url VARCHAR(1000) NULL,
    resume_filename VARCHAR(255) NULL,
    photo_filename VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_student_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_student_profile_education (education(100))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    application_id BIGINT UNSIGNED NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notification_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_notification_application FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE SET NULL,
    INDEX idx_notifications_user_read (user_id, is_read, created_at)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS oauth_accounts (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    provider ENUM('google','linkedin','github') NOT NULL,
    provider_subject VARCHAR(255) NOT NULL,
    provider_email VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_oauth_provider_subject (provider, provider_subject),
    UNIQUE KEY uq_oauth_user_provider (user_id, provider),
    INDEX idx_oauth_email (provider_email),
    CONSTRAINT fk_oauth_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_password_reset_email (email),
    INDEX idx_password_reset_expiry (expires_at)
) ENGINE=InnoDB;
