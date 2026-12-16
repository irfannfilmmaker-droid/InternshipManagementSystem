-- Upgrade an existing internship_management database without deleting data.
-- This migration is designed to handle a student_profiles table that may already
-- exist from the earlier student-location experiment. Safe to run more than once.
USE internship_management;

-- Add verification fields only when missing. Existing company profile rows receive
-- 'approved'; the default is then changed so NEW company accounts are pending.
SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='verification_status')=0,
  'ALTER TABLE company_profiles ADD COLUMN verification_status ENUM(''pending'',''approved'',''rejected'') NOT NULL DEFAULT ''approved''',
  'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='verification_note')=0,
  'ALTER TABLE company_profiles ADD COLUMN verification_note VARCHAR(1000) NULL',
  'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

ALTER TABLE company_profiles
    MODIFY verification_status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending';

-- Keep older company accounts that do not yet have a profile. They are approved
-- so this upgrade doesn't unexpectedly stop existing companies from posting.
INSERT INTO company_profiles (user_id, company_name, company_email, verification_status)
SELECT u.id, u.name, u.email, 'approved'
FROM users u
LEFT JOIN company_profiles cp ON cp.user_id = u.id
WHERE u.role = 'company' AND cp.user_id IS NULL;

-- Store the resume snapshot attached to each application; add only if missing.
SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='applications' AND column_name='resume_filename')=0,
  'ALTER TABLE applications ADD COLUMN resume_filename VARCHAR(255) NULL',
  'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

-- Create a complete student profile table for databases where it does not yet exist.
-- If an earlier version created this table with only a location column, the checks
-- below add the missing fields without removing that legacy column or its data.
CREATE TABLE IF NOT EXISTS student_profiles (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL UNIQUE,
    phone VARCHAR(50) NULL,
    education VARCHAR(500) NULL,
    skills LONGTEXT NULL,
    summary TEXT NULL,
    resume_filename VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_student_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_student_profile_education (education(100))
) ENGINE=InnoDB;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='phone')=0,
  'ALTER TABLE student_profiles ADD COLUMN phone VARCHAR(50) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='education')=0,
  'ALTER TABLE student_profiles ADD COLUMN education VARCHAR(500) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='skills')=0,
  'ALTER TABLE student_profiles ADD COLUMN skills LONGTEXT NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='summary')=0,
  'ALTER TABLE student_profiles ADD COLUMN summary TEXT NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='resume_filename')=0,
  'ALTER TABLE student_profiles ADD COLUMN resume_filename VARCHAR(255) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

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

-- Create profile rows for existing students without touching their account data.
INSERT INTO student_profiles (user_id)
SELECT u.id FROM users u
LEFT JOIN student_profiles sp ON sp.user_id = u.id
WHERE u.role = 'student' AND sp.user_id IS NULL;


-- Professional profile additions. These checks make this section safe to rerun.
SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='headline')=0,
  'ALTER TABLE student_profiles ADD COLUMN headline VARCHAR(300) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='work_history')=0,
  'ALTER TABLE student_profiles ADD COLUMN work_history LONGTEXT NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='linkedin_url')=0,
  'ALTER TABLE student_profiles ADD COLUMN linkedin_url VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='github_url')=0,
  'ALTER TABLE student_profiles ADD COLUMN github_url VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='portfolio_url')=0,
  'ALTER TABLE student_profiles ADD COLUMN portfolio_url VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='photo_filename')=0,
  'ALTER TABLE student_profiles ADD COLUMN photo_filename VARCHAR(255) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='headline')=0,
  'ALTER TABLE company_profiles ADD COLUMN headline VARCHAR(300) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='summary')=0,
  'ALTER TABLE company_profiles ADD COLUMN summary TEXT NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='linkedin_url')=0,
  'ALTER TABLE company_profiles ADD COLUMN linkedin_url VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='github_url')=0,
  'ALTER TABLE company_profiles ADD COLUMN github_url VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='photo_filename')=0,
  'ALTER TABLE company_profiles ADD COLUMN photo_filename VARCHAR(255) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

-- Provider identities are separate so an account can use more than one sign-in method.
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


SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='specialties')=0,
  'ALTER TABLE company_profiles ADD COLUMN specialties LONGTEXT NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;


-- Internship application tracking and student contact fields.
ALTER TABLE applications MODIFY status ENUM('Viewed','Selected','Rejected','Pending') NOT NULL DEFAULT 'Pending';

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='age')=0,
  'ALTER TABLE student_profiles ADD COLUMN age TINYINT UNSIGNED NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='student_profiles' AND column_name='address')=0,
  'ALTER TABLE student_profiles ADD COLUMN address VARCHAR(1000) NULL', 'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;


-- Company photo column required by the student internship listing.
SET @feature_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='company_profiles' AND column_name='photo_filename')=0,
  'ALTER TABLE company_profiles ADD COLUMN photo_filename VARCHAR(255) NULL',
  'SELECT 1'
);
PREPARE feature_stmt FROM @feature_sql; EXECUTE feature_stmt; DEALLOCATE PREPARE feature_stmt;

-- Password reset links are stored as hashes and expire after 30 minutes.
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_password_reset_email (email),
    INDEX idx_password_reset_expiry (expires_at)
) ENGINE=InnoDB;
