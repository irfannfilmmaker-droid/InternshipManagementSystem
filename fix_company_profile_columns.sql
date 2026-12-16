USE internship_management;

-- The company profile save query in main_website/app.py writes these fields.
-- They were missing from the company_profiles table shown in your output.
ALTER TABLE company_profiles
    ADD COLUMN country VARCHAR(100) NOT NULL DEFAULT 'India',
    ADD COLUMN city VARCHAR(150) NULL;

-- Confirm the columns are present.
SHOW COLUMNS FROM company_profiles LIKE 'country';
SHOW COLUMNS FROM company_profiles LIKE 'city';
