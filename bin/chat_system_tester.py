#!/usr/bin/env python3
"""
聊天系统压力测试脚本
用于测试系统的并发量、稳定性和性能指标
"""

import subprocess
import threading
import time
import json
import socket
import random
import logging
import argparse
import sys
from collections import defaultdict
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('chat_system_test.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ChatClientSimulator:
    """模拟聊天客户端"""
    
    def __init__(self, client_id, server_ip='127.0.0.1', server_port=6000):
        self.client_id = client_id
        self.server_ip = server_ip
        self.server_port = server_port
        self.socket = None
        self.is_connected = False
        self.user_id = None
        self.friends = []
        self.groups = []
        self.message_count = 0
        self.error_count = 0
        
    def connect(self):
        """连接到服务器"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10)
            self.socket.connect((self.server_ip, self.server_port))
            self.is_connected = True
            logger.debug(f"Client {self.client_id}: Connected to server")
            return True
        except Exception as e:
            logger.error(f"Client {self.client_id}: Connection failed: {e}")
            self.error_count += 1
            return False
    
    def send_command(self, command):
        """发送命令到服务器"""
        if not self.is_connected:
            return None
            
        try:
            self.socket.sendall((command + '\n').encode('utf-8'))
            # 接收响应
            response = self.socket.recv(4096).decode('utf-8').strip()
            logger.debug(f"Client {self.client_id}: Sent '{command}', Got: {response}")
            return response
        except Exception as e:
            logger.error(f"Client {self.client_id}: Send command failed: {e}")
            self.error_count += 1
            return None
    
    def register(self):
        """注册新用户"""
        username = f"testuser_{self.client_id}_{random.randint(1000, 9999)}"
        password = "test123"
        
        # 模拟菜单选择
        self.send_command("2")  # 选择注册
        time.sleep(0.1)
        
        # 输入用户名
        self.send_command(username)
        time.sleep(0.1)
        
        # 输入密码
        response = self.send_command(password)
        
        # 解析响应获取userid
        if response and "userid is" in response:
            try:
                parts = response.split()
                userid_idx = parts.index("userid") + 2
                self.user_id = int(parts[userid_idx].strip(','))
                logger.info(f"Client {self.client_id}: Registered as {username}, userid: {self.user_id}")
                return True
            except:
                pass
        return False
    
    def login(self, userid, password="123456"):
        """登录系统"""
        # 模拟菜单选择
        self.send_command("1")  # 选择登录
        time.sleep(0.1)
        
        # 输入userid
        self.send_command(str(userid))
        time.sleep(0.1)
        
        # 输入密码
        response = self.send_command(password)
        
        if response and "login success" in response.lower():
            self.user_id = userid
            logger.info(f"Client {self.client_id}: Logged in as user {userid}")
            return True
        return False
    
    def add_friend(self, friend_id):
        """添加好友"""
        response = self.send_command(f"addfriend:{friend_id}")
        if response and "success" in response.lower():
            self.friends.append(friend_id)
            return True
        return False
    
    def send_message(self, friend_id, message):
        """发送一对一消息"""
        response = self.send_command(f"chat:{friend_id}:{message}")
        self.message_count += 1
        return response is not None
    
    def create_group(self, group_name, group_desc):
        """创建群组"""
        response = self.send_command(f"creategroup:{group_name}:{group_desc}")
        if response and "success" in response.lower():
            # 解析群组ID
            try:
                group_id = int(response.split()[-1].strip('.'))
                self.groups.append(group_id)
                return group_id
            except:
                return None
        return None
    
    def group_chat(self, group_id, message):
        """发送群聊消息"""
        response = self.send_command(f"groupchat:{group_id}:{message}")
        self.message_count += 1
        return response is not None
    
    def logout(self):
        """退出登录"""
        self.send_command("loginout")
        time.sleep(0.1)
    
    def disconnect(self):
        """断开连接"""
        if self.socket:
            self.socket.close()
        self.is_connected = False

class PerformanceTest:
    """性能测试主类"""
    
    def __init__(self, server_ip='127.0.0.1', server_port=6000):
        self.server_ip = server_ip
        self.server_port = server_port
        self.clients = []
        self.test_results = {}
        self.start_time = None
        self.stats = defaultdict(int)
        
    def start_server(self):
        """启动服务器（如果本地测试）"""
        logger.info("Starting server...")
        try:
            # 假设服务器在build/src/server目录下
            self.server_process = subprocess.Popen(
                ["./build/src/server/ChatServer"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            time.sleep(3)  # 给服务器启动时间
            logger.info("Server started")
            return True
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            return False
    
    def stop_server(self):
        """停止服务器"""
        if hasattr(self, 'server_process'):
            self.server_process.terminate()
            self.server_process.wait()
            logger.info("Server stopped")
    
    def test_connection_load(self, num_clients=100, duration=30):
        """
        测试连接负载
        num_clients: 并发客户端数量
        duration: 测试持续时间(秒)
        """
        logger.info(f"Starting connection load test: {num_clients} clients, {duration} seconds")
        self.start_time = time.time()
        threads = []
        
        def client_worker(client_id):
            """单个客户端的工作线程"""
            client = ChatClientSimulator(client_id, self.server_ip, self.server_port)
            self.clients.append(client)
            
            # 连接
            if client.connect():
                self.stats['connected'] += 1
                
                # 保持连接一段时间
                time.sleep(duration)
                
                # 断开连接
                client.disconnect()
                self.stats['disconnected'] += 1
            else:
                self.stats['failed_connections'] += 1
        
        # 创建并启动客户端线程
        for i in range(num_clients):
            thread = threading.Thread(target=client_worker, args=(i,))
            threads.append(thread)
            thread.start()
            
            # 控制连接速率，避免瞬间冲击
            if i % 10 == 0 and i > 0:
                time.sleep(0.1)
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        elapsed = time.time() - self.start_time
        logger.info(f"Connection load test completed in {elapsed:.2f} seconds")
        logger.info(f"Stats: {dict(self.stats)}")
        
        return {
            'test_type': 'connection_load',
            'total_clients': num_clients,
            'duration': duration,
            'connected': self.stats['connected'],
            'failed': self.stats['failed_connections'],
            'success_rate': self.stats['connected'] / num_clients * 100,
            'elapsed_time': elapsed
        }
    
    def test_message_throughput(self, num_clients=50, messages_per_client=20):
        """
        测试消息吞吐量
        num_clients: 客户端数量
        messages_per_client: 每个客户端发送的消息数
        """
        logger.info(f"Starting message throughput test: {num_clients} clients, {messages_per_client} messages each")
        
        # 先注册所有用户
        registered_users = []
        for i in range(num_clients):
            client = ChatClientSimulator(i, self.server_ip, self.server_port)
            if client.connect():
                if client.register():
                    registered_users.append(client.user_id)
                client.disconnect()
            time.sleep(0.01)  # 避免过快
        
        logger.info(f"Registered {len(registered_users)} users")
        
        # 重新连接并发送消息
        self.start_time = time.time()
        threads = []
        message_lock = threading.Lock()
        
        def message_worker(client_idx, user_id):
            """消息发送工作线程"""
            client = ChatClientSimulator(f"msg_{client_idx}", self.server_ip, self.server_port)
            if client.connect() and client.login(user_id):
                # 随机选择接收者
                for msg_idx in range(messages_per_client):
                    receiver = random.choice([uid for uid in registered_users if uid != user_id])
                    message = f"Test message {msg_idx} from {user_id} at {time.time()}"
                    
                    if client.send_message(receiver, message):
                        with message_lock:
                            self.stats['messages_sent'] += 1
                    
                    # 随机间隔
                    time.sleep(random.uniform(0.01, 0.1))
                
                client.disconnect()
        
        # 启动消息发送线程
        for idx, user_id in enumerate(registered_users[:num_clients]):
            thread = threading.Thread(target=message_worker, args=(idx, user_id))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        elapsed = time.time() - self.start_time
        total_messages = self.stats['messages_sent']
        throughput = total_messages / elapsed if elapsed > 0 else 0
        
        logger.info(f"Message throughput test completed")
        logger.info(f"Total messages sent: {total_messages}")
        logger.info(f"Elapsed time: {elapsed:.2f} seconds")
        logger.info(f"Throughput: {throughput:.2f} messages/second")
        
        return {
            'test_type': 'message_throughput',
            'clients': num_clients,
            'messages_per_client': messages_per_client,
            'total_messages': total_messages,
            'elapsed_time': elapsed,
            'throughput': throughput
        }
    
    def test_group_chat_scenario(self, num_groups=5, users_per_group=10):
        """
        测试群聊场景
        num_groups: 群组数量
        users_per_group: 每个群组的用户数
        """
        logger.info(f"Starting group chat test: {num_groups} groups, {users_per_group} users per group")
        
        # 注册用户
        all_users = []
        for i in range(num_groups * users_per_group):
            client = ChatClientSimulator(i, self.server_ip, self.server_port)
            if client.connect():
                if client.register():
                    all_users.append({
                        'id': client.user_id,
                        'client': client
                    })
                else:
                    client.disconnect()
            time.sleep(0.01)
        
        logger.info(f"Registered {len(all_users)} users for group chat test")
        
        # 创建群组
        groups = []
        for i in range(num_groups):
            creator = all_users[i * users_per_group]
            group_name = f"TestGroup_{i}"
            group_desc = f"Group for testing {i}"
            
            if creator['client'].login(creator['id']):
                group_id = creator['client'].create_group(group_name, group_desc)
                if group_id:
                    groups.append({
                        'id': group_id,
                        'creator': creator['id'],
                        'members': [creator['id']]
                    })
                    logger.info(f"Created group {group_id}")
                creator['client'].logout()
        
        # 加入群组并发送消息
        self.start_time = time.time()
        group_messages = 0
        
        for group_idx, group in enumerate(groups):
            # 分配成员
            start_idx = group_idx * users_per_group
            group_users = all_users[start_idx:start_idx + users_per_group]
            
            for user_info in group_users[1:]:  # 跳过创建者
                client = user_info['client']
                if client.login(user_info['id']):
                    # 加入群组
                    client.send_command(f"addgroup:{group['id']}")
                    group['members'].append(user_info['id'])
                    
                    # 发送群消息
                    message = f"Hello from {user_info['id']} in group {group['id']}"
                    if client.group_chat(group['id'], message):
                        group_messages += 1
                    
                    client.logout()
            
            # 创建者发送消息
            creator_client = group_users[0]['client']
            if creator_client.login(creator['id']):
                for _ in range(3):  # 创建者发送3条消息
                    message = f"Group message from creator {creator['id']}"
                    if creator_client.group_chat(group['id'], message):
                        group_messages += 1
                creator_client.logout()
        
        elapsed = time.time() - self.start_time
        
        logger.info(f"Group chat test completed")
        logger.info(f"Groups created: {len(groups)}")
        logger.info(f"Total group messages: {group_messages}")
        logger.info(f"Elapsed time: {elapsed:.2f} seconds")
        
        # 清理
        for user_info in all_users:
            user_info['client'].disconnect()
        
        return {
            'test_type': 'group_chat',
            'num_groups': len(groups),
            'users_per_group': users_per_group,
            'total_messages': group_messages,
            'elapsed_time': elapsed
        }
    
    def test_stability(self, duration=300, concurrent_users=100):
        """
        稳定性测试（长时间运行）
        duration: 测试持续时间(秒)
        concurrent_users: 并发用户数
        """
        logger.info(f"Starting stability test: {duration} seconds, {concurrent_users} concurrent users")
        
        self.start_time = time.time()
        end_time = self.start_time + duration
        
        # 注册用户池
        user_pool = []
        for i in range(concurrent_users * 2):  # 两倍的用户池用于轮换
            client = ChatClientSimulator(f"stab_{i}", self.server_ip, self.server_port)
            if client.connect():
                if client.register():
                    user_pool.append({
                        'id': client.user_id,
                        'client': client
                    })
                    client.disconnect()
                else:
                    client.disconnect()
            time.sleep(0.01)
        
        logger.info(f"Prepared {len(user_pool)} users for stability test")
        
        active_clients = []
        cycles = 0
        total_messages = 0
        
        while time.time() < end_time:
            cycles += 1
            
            # 随机选择用户登录并活动
            num_active = random.randint(concurrent_users // 2, concurrent_users)
            selected_users = random.sample(user_pool, min(num_active, len(user_pool)))
            
            threads = []
            
            def user_activity(user_info):
                """用户活动：登录、发送消息、退出"""
                client = user_info['client']
                
                try:
                    # 重新连接
                    if not client.is_connected:
                        client.connect()
                    
                    if client.login(user_info['id']):
                        # 随机活动
                        activity = random.choice(['message', 'friend_request', 'group_chat', 'idle'])
                        
                        if activity == 'message' and selected_users:
                            # 发送消息
                            receiver = random.choice([u for u in selected_users if u['id'] != user_info['id']])
                            if receiver:
                                message = f"Stability test msg from {user_info['id']} at cycle {cycles}"
                                if client.send_message(receiver['id'], message):
                                    nonlocal total_messages
                                    total_messages += 1
                        
                        elif activity == 'friend_request' and selected_users:
                            # 发送好友请求
                            target = random.choice([u for u in selected_users if u['id'] != user_info['id']])
                            if target:
                                client.add_friend(target['id'])
                        
                        # 随机退出或保持登录
                        if random.random() < 0.3:  # 30%概率退出
                            client.logout()
                            client.disconnect()
                
                except Exception as e:
                    logger.warning(f"User activity error: {e}")
            
            # 启动活动线程
            for user_info in selected_users:
                thread = threading.Thread(target=user_activity, args=(user_info,))
                threads.append(thread)
                thread.start()
            
            for thread in threads:
                thread.join()
            
            # 报告进度
            if cycles % 10 == 0:
                elapsed = time.time() - self.start_time
                logger.info(f"Stability test: {elapsed:.0f}/{duration}s, "
                          f"Cycle {cycles}, Messages: {total_messages}")
            
            time.sleep(5)  # 每个周期间隔
        
        # 清理
        for user_info in user_pool:
            if user_info['client'].is_connected:
                user_info['client'].disconnect()
        
        elapsed = time.time() - self.start_time
        logger.info(f"Stability test completed")
        logger.info(f"Total cycles: {cycles}")
        logger.info(f"Total messages: {total_messages}")
        logger.info(f"Total duration: {elapsed:.2f} seconds")
        
        return {
            'test_type': 'stability',
            'duration': elapsed,
            'cycles': cycles,
            'total_messages': total_messages,
            'concurrent_users': concurrent_users
        }
    
    def run_all_tests(self, output_file='test_results.json'):
        """运行所有测试"""
        results = {}
        
        try:
            # 1. 连接负载测试
            logger.info("=" * 50)
            logger.info("TEST 1: Connection Load Test")
            logger.info("=" * 50)
            results['connection_load'] = self.test_connection_load(
                num_clients=200,  # 可以根据实际情况调整
                duration=60
            )
            
            # 2. 消息吞吐量测试
            logger.info("\n" + "=" * 50)
            logger.info("TEST 2: Message Throughput Test")
            logger.info("=" * 50)
            results['message_throughput'] = self.test_message_throughput(
                num_clients=50,
                messages_per_client=30
            )
            
            # 3. 群聊场景测试
            logger.info("\n" + "=" * 50)
            logger.info("TEST 3: Group Chat Test")
            logger.info("=" * 50)
            results['group_chat'] = self.test_group_chat_scenario(
                num_groups=3,
                users_per_group=8
            )
            
            # 4. 稳定性测试（短期）
            logger.info("\n" + "=" * 50)
            logger.info("TEST 4: Stability Test (short)")
            logger.info("=" * 50)
            results['stability'] = self.test_stability(
                duration=120,  # 2分钟稳定性测试
                concurrent_users=30
            )
            
            # 保存结果
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2)
            
            # 生成总结报告
            self.generate_report(results)
            
            return results
            
        except Exception as e:
            logger.error(f"Test failed with error: {e}")
            return None
    
    def generate_report(self, results):
        """生成测试报告"""
        report_file = 'test_report.md'
        
        with open(report_file, 'w') as f:
            f.write("# 聊天系统性能测试报告\n\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            for test_name, result in results.items():
                f.write(f"## {test_name.replace('_', ' ').title()}\n\n")
                
                if test_name == 'connection_load':
                    f.write(f"- 测试客户端数: {result['total_clients']}\n")
                    f.write(f"- 成功连接数: {result['connected']}\n")
                    f.write(f"- 连接成功率: {result['success_rate']:.2f}%\n")
                    f.write(f"- 测试时长: {result['elapsed_time']:.2f}秒\n\n")
                
                elif test_name == 'message_throughput':
                    f.write(f"- 客户端数量: {result['clients']}\n")
                    f.write(f"- 每客户端消息数: {result['messages_per_client']}\n")
                    f.write(f"- 总消息数: {result['total_messages']}\n")
                    f.write(f"- 吞吐量: {result['throughput']:.2f} 消息/秒\n")
                    f.write(f"- 测试时长: {result['elapsed_time']:.2f}秒\n\n")
                
                elif test_name == 'group_chat':
                    f.write(f"- 群组数量: {result['num_groups']}\n")
                    f.write(f"- 每群组用户数: {result['users_per_group']}\n")
                    f.write(f"- 总消息数: {result['total_messages']}\n")
                    f.write(f"- 测试时长: {result['elapsed_time']:.2f}秒\n\n")
                
                elif test_name == 'stability':
                    f.write(f"- 测试时长: {result['duration']:.2f}秒\n")
                    f.write(f"- 并发用户数: {result['concurrent_users']}\n")
                    f.write(f"- 测试周期数: {result['cycles']}\n")
                    f.write(f"- 总消息数: {result['total_messages']}\n\n")
            
            # 添加建议
            f.write("## 建议\n\n")
            
            # 基于结果给出建议
            if 'connection_load' in results:
                success_rate = results['connection_load']['success_rate']
                if success_rate < 95:
                    f.write("- ⚠️ 连接成功率较低，建议检查服务器连接池配置\n")
                else:
                    f.write("- ✅ 连接性能良好\n")
            
            if 'message_throughput' in results:
                throughput = results['message_throughput']['throughput']
                if throughput < 100:
                    f.write("- ⚠️ 消息吞吐量较低，建议优化消息处理逻辑\n")
                elif throughput > 1000:
                    f.write("- ✅ 消息吞吐量优秀\n")
                else:
                    f.write("- ⚠️ 消息吞吐量一般，有优化空间\n")
        
        logger.info(f"测试报告已生成: {report_file}")

def main():
    parser = argparse.ArgumentParser(description='聊天系统性能测试工具')
    parser.add_argument('--server', default='127.0.0.1', help='服务器IP地址')
    parser.add_argument('--port', type=int, default=6000, help='服务器端口')
    parser.add_argument('--test', choices=['all', 'connection', 'throughput', 'group', 'stability'], 
                       default='all', help='测试类型')
    parser.add_argument('--clients', type=int, default=100, help='客户端数量')
    parser.add_argument('--duration', type=int, default=60, help='测试持续时间(秒)')
    parser.add_argument('--start-server', action='store_true', help='自动启动服务器')
    
    args = parser.parse_args()
    
    # 创建测试器
    tester = PerformanceTest(args.server, args.port)
    
    # 如果需要，启动服务器
    if args.start_server:
        if not tester.start_server():
            logger.error("Failed to start server. Exiting.")
            sys.exit(1)
    
    try:
        if args.test == 'all':
            # 运行所有测试
            results = tester.run_all_tests()
        else:
            # 运行单个测试
            if args.test == 'connection':
                result = tester.test_connection_load(args.clients, args.duration)
            elif args.test == 'throughput':
                result = tester.test_message_throughput(args.clients, 20)
            elif args.test == 'group':
                result = tester.test_group_chat_scenario(3, 5)
            elif args.test == 'stability':
                result = tester.test_stability(args.duration, args.clients)
            
            # 保存结果
            with open('single_test_result.json', 'w') as f:
                json.dump({args.test: result}, f, indent=2)
            
            logger.info(f"Test result saved to single_test_result.json")
        
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    except Exception as e:
        logger.error(f"Test failed: {e}")
    finally:
        # 停止服务器（如果由脚本启动）
        if args.start_server:
            tester.stop_server()
        
        logger.info("Test completed")

if __name__ == '__main__':
    main()