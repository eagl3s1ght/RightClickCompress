import ctypes
import os
import sys
import winreg as reg

# Note admin is only needed to add right click commands to the registry


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def run_as_admin():
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, " ".join(sys.argv), None, 1)


def add_registry_entries():
    current_dir = os.path.dirname(os.path.realpath(__file__))
    file_types = ['.jpg', '.jpeg', '.png',
                  '.mp4', '.mov', '.wav', '.avi', '.webp']

    levels = [('Light', 1), ('Default', 3), ('High', 5)]

    for file_type in file_types:
        # 1) Main Compress File (Default)
        main_path = f'SystemFileAssociations\\{file_type}\\shell\\Compress File'
        main_cmd = f'"{os.path.join(current_dir, "run.bat")}" --level 3 "%1"'
        try:
            reg_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, main_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(reg_key, '', 0, reg.REG_SZ, 'Compress File')
            reg.CloseKey(reg_key)
            cmd_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, main_path + r'\command', 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(cmd_key, '', 0, reg.REG_SZ, main_cmd)
            reg.CloseKey(cmd_key)
        except Exception as e:
            print(f"Failed to create main registry entry for {file_type}: {e}")

        # 2) Compress File Options (Submenu)
        menu_path = f'SystemFileAssociations\\{file_type}\\shell\\CompressMenu'
        try:
            menu_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, menu_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(menu_key, 'MUIVerb', 0, reg.REG_SZ, 'Compress File Options')
            reg.SetValueEx(menu_key, 'SubCommands', 0, reg.REG_SZ, '')
            reg.CloseKey(menu_key)

            # 2a) Light
            light_path = menu_path + r'\shell\Light'
            light_cmd = f'"{os.path.join(current_dir, "run.bat")}" --level 1 "%1"'
            light_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, light_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(light_key, '', 0, reg.REG_SZ, 'Light')
            reg.CloseKey(light_key)
            light_cmd_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, light_path + r'\command', 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(light_cmd_key, '', 0, reg.REG_SZ, light_cmd)
            reg.CloseKey(light_cmd_key)

            # 2b) High
            high_path = menu_path + r'\shell\High'
            high_cmd = f'"{os.path.join(current_dir, "run.bat")}" --level 5 "%1"'
            high_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, high_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(high_key, '', 0, reg.REG_SZ, 'High')
            reg.CloseKey(high_key)
            high_cmd_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, high_path + r'\command', 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(high_cmd_key, '', 0, reg.REG_SZ, high_cmd)
            reg.CloseKey(high_cmd_key)

            # 2c) Uninstall Context Menu
            uninst_path = menu_path + r'\shell\Uninstall'
            uninst_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, uninst_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(uninst_key, 'MUIVerb', 0, reg.REG_SZ, 'Uninstall Context Menu')
            reg.SetValueEx(uninst_key, 'SubCommands', 0, reg.REG_SZ, '')
            reg.CloseKey(uninst_key)

            # 2c i) Yes, uninstall
            yes_path = uninst_path + r'\shell\Yes'
            # Path to uninstall.bat which is in the parent directory of src
            uninstall_bat_path = os.path.join(os.path.dirname(current_dir), "uninstall.bat")
            yes_cmd = f'"{uninstall_bat_path}" -y'
            yes_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, yes_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(yes_key, '', 0, reg.REG_SZ, 'Yes, uninstall')
            reg.CloseKey(yes_key)
            yes_cmd_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, yes_path + r'\command', 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(yes_cmd_key, '', 0, reg.REG_SZ, yes_cmd)
            reg.CloseKey(yes_cmd_key)

            # 2c ii) No, keep the context compress file menu options
            no_path = uninst_path + r'\shell\No'
            no_cmd = 'cmd /c exit'
            no_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, no_path, 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(no_key, '', 0, reg.REG_SZ, 'No, keep the context compress file menu options')
            reg.CloseKey(no_key)
            no_cmd_key = reg.CreateKeyEx(reg.HKEY_CLASSES_ROOT, no_path + r'\command', 0, reg.KEY_SET_VALUE)
            reg.SetValueEx(no_cmd_key, '', 0, reg.REG_SZ, no_cmd)
            reg.CloseKey(no_cmd_key)

        except Exception as e:
            print(f"Failed to create submenu registry entries for {file_type}: {e}")


def main():
    # Check if the program is running with admin rights
    if not is_admin():
        # Try to elevate privileges
        run_as_admin()
    else:
        # Add registry entries
        add_registry_entries()


if __name__ == '__main__':
    main()
