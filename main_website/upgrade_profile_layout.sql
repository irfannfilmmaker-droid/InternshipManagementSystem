-- Profile editor layout fields (safe to run more than once).
-- Run against the existing internship_management database.
USE internship_management;

SET @has_student_country = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'student_profiles' AND column_name = 'country'
);
SET @stmt = IF(@has_student_country = 0,
  'ALTER TABLE student_profiles ADD COLUMN country VARCHAR(100) NULL AFTER education',
  'SELECT 1');
PREPARE profile_stmt FROM @stmt; EXECUTE profile_stmt; DEALLOCATE PREPARE profile_stmt;

SET @has_student_city = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'student_profiles' AND column_name = 'city'
);
SET @stmt = IF(@has_student_city = 0,
  'ALTER TABLE student_profiles ADD COLUMN city VARCHAR(150) NULL AFTER country',
  'SELECT 1');
PREPARE profile_stmt FROM @stmt; EXECUTE profile_stmt; DEALLOCATE PREPARE profile_stmt;

SET @has_company_country = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'company_profiles' AND column_name = 'country'
);
SET @stmt = IF(@has_company_country = 0,
  'ALTER TABLE company_profiles ADD COLUMN country VARCHAR(100) NULL AFTER address',
  'SELECT 1');
PREPARE profile_stmt FROM @stmt; EXECUTE profile_stmt; DEALLOCATE PREPARE profile_stmt;

SET @has_company_city = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'company_profiles' AND column_name = 'city'
);
SET @stmt = IF(@has_company_city = 0,
  'ALTER TABLE company_profiles ADD COLUMN city VARCHAR(150) NULL AFTER country',
  'SELECT 1');
PREPARE profile_stmt FROM @stmt; EXECUTE profile_stmt; DEALLOCATE PREPARE profile_stmt;
