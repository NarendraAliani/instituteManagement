import os
file_path = r'd:\IMS\src\core\migrations\0002_postgresql_rls_hardening.py'
if os.path.exists(file_path):
    os.remove(file_path)
    print("Deleted successfully")
else:
    print("File not found")
