import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_client import SSHClient


def test_ssh_connection():
    print("=" * 50)
    print("测试 SSH 连接")
    print("=" * 50)
    
    client = SSHClient()
    
    print("\n1. 正在连接服务器...")
    if not client.connect():
        print("   ❌ 连接失败!")
        return False
    print("   ✅ 连接成功!")
    
    print("\n2. 测试命令执行...")
    output, error, code = client.execute_command("echo 'Hello from remote server'")
    if code == 0:
        print(f"   ✅ 命令执行成功: {output.strip()}")
    else:
        print(f"   ❌ 命令执行失败: {error}")
    
    print("\n3. 获取主目录...")
    home_dir = client.get_home_directory()
    print(f"   ✅ 主目录: {home_dir}")
    
    print("\n4. 列出主目录内容...")
    items = client.list_directory(home_dir)
    if items:
        print(f"   ✅ 找到 {len(items)} 个项目")
        for item in items[:5]:
            item_type = "📁" if item['is_dir'] else "📄"
            print(f"      {item_type} {item['name']} ({item['size']} bytes)")
        if len(items) > 5:
            print(f"      ... 还有 {len(items) - 5} 个项目")
    else:
        print("   ⚠️  目录为空或无法读取")
    
    print("\n5. 测试磁盘使用命令...")
    output, error, code = client.execute_command("df -h")
    if code == 0:
        print("   ✅ 磁盘使用信息:")
        for line in output.strip().split('\n'):
            print(f"      {line}")
    else:
        print(f"   ⚠️  无法获取磁盘信息: {error}")
    
    print("\n" + "=" * 50)
    print("SSH 连接测试完成!")
    print("=" * 50)
    
    client.disconnect()
    return True


def create_test_file(size_mb: int = 100):
    print("\n" + "=" * 50)
    print(f"创建 {size_mb}MB 测试文件")
    print("=" * 50)
    
    client = SSHClient()
    
    print("\n1. 正在连接服务器...")
    if not client.connect():
        print("   ❌ 连接失败!")
        return False
    print("   ✅ 连接成功!")
    
    home_dir = client.get_home_directory()
    test_file = home_dir.rstrip('/') + f'/test_{size_mb}mb_random.bin'
    
    print(f"\n2. 正在创建 {size_mb}MB 随机文件...")
    print(f"   路径: {test_file}")
    print("   这可能需要一些时间，请耐心等待...")
    
    if client.create_test_file(test_file, size_mb):
        print("   ✅ 文件创建成功!")
        
        print("\n3. 验证文件大小...")
        file_size = client.get_file_size(test_file)
        expected_size = size_mb * 1024 * 1024
        
        if file_size == expected_size:
            print(f"   ✅ 文件大小正确: {file_size} bytes ({size_mb} MB)")
        else:
            print(f"   ⚠️  文件大小: {file_size} bytes (预期: {expected_size} bytes)")
        
        print(f"\n4. 测试文件已创建: {test_file}")
        print("   您可以在GUI中查看此文件的磁盘占用情况")
    else:
        print("   ❌ 文件创建失败!")
    
    client.disconnect()
    return True


if __name__ == "__main__":
    size_mb = 100
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "--test-connection":
            test_ssh_connection()
            sys.exit(0)
        elif sys.argv[1] == "--create-test":
            if len(sys.argv) > 2:
                try:
                    size_mb = int(sys.argv[2])
                except ValueError:
                    print(f"无效的大小参数: {sys.argv[2]}，使用默认值 100MB")
            create_test_file(size_mb)
            sys.exit(0)
    
    print("磁盘空间分析器 - 测试工具")
    print("\n用法:")
    print("  python test.py --test-connection    测试SSH连接")
    print("  python test.py --create-test [MB]   创建测试文件 (默认100MB)")
    print("\n或者直接运行主程序:")
    print("  python main.py                       启动GUI界面")
    print("  python main.py --create-test [MB]    启动GUI并创建测试文件")
