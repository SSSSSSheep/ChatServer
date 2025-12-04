#include <chrono>
#include <ctime>
#include <iostream>
#include <json.hpp>
#include <string>
#include <thread>
#include <vector>
using namespace std;
using json = nlohmann::json;

#include <arpa/inet.h>
#include <atomic>
#include <netinet/in.h>
#include <semaphore.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

#include "group.hpp"
#include "public.hpp"
#include "user.hpp"

//记录当前系统登录的用户信息
User g_currentUser;
//记录当前登录用户的好友列表信息
vector<User> g_currentUserFriendList;
//记录当前登录用户的群组列表信息
vector<Group> g_currentUserGroupList;
//显示当前登录成功用户的基本信息
void showCurrentUserData();

//用于读写线程之间的通信
sem_t rwsem;
//记录登录状态是否成功
atomic_bool g_isLoginSuccess(false);

//控制主菜单聊天页面程序
bool isMainMenuRunning = false;

//接收线程
void readTaskHandler(int clientfd);

//获取系统时间（聊天信息需要添加时间信息）
string getCurrentTime();

//主聊天页面程序
void mainMenu(int clientfd);

int main(int argc, char **argv) {
	if (argc < 3) {
		cout << "command invalid! example: ./ChatCilent 127.0.0.1 6000" << endl;
		exit(-1);
	}

	//解析通过命令行传参的ip和port
	char *ip = argv[1];
	uint16_t port = atoi(argv[2]);

	//创建client端的socket
	int clientfd = socket(AF_INET, SOCK_STREAM, 0);
	if (-1 == clientfd) {
		cerr << "sockfd create error" << endl;
		exit(-1);
	}

	//填写client需要连接的server信息ip+port
	sockaddr_in server;
	memset(&server, 0, sizeof(sockaddr_in));

	server.sin_family = AF_INET;
	server.sin_port = htons(port);
	server.sin_addr.s_addr = inet_addr(ip);

	// client和server进行连接
	if (-1 == connect(clientfd, (sockaddr *)&server, sizeof(sockaddr_in))) {
		cerr << "connect server error" << endl;
		close(clientfd);
		exit(-1);
	}

	//初始化读写线程通信用的信号量
	sem_init(&rwsem, 0, 0);
	//连接服务器成功，启动子线程
	std::thread readTask(readTaskHandler, clientfd);
	readTask.detach();

	// main 线程用于接收用户输入，负责发送数据
	while (true) {
		//显示首页面 登录、注册、退出
		cout << "============================" << endl;
		cout << "1. login" << endl;
		cout << "2. register" << endl;
		cout << "3. quit" << endl;
		cout << "============================" << endl;
		cout << "choice:";
		int choice = 0;
		cin >> choice;
		cin.get(); //读掉缓冲区残留的回车

		switch (choice) {
		case 1: // login业务
		{
			int id = 0;
			char pwd[50] = {0};
			cout << "userid:";
			cin >> id;
			cin.get(); //读掉缓冲区残留的回车
			cout << "userpassword:";
			cin.getline(pwd, 50);

			json js;
			js["msgid"] = LOGIN_MSG;
			js["id"] = id;
			js["password"] = pwd;
			string request = js.dump();

			g_isLoginSuccess = false;

			int len = send(clientfd, request.c_str(), strlen(request.c_str()) + 1, 0);
			if (len == -1) {
				cerr << "send login msg error:" << request << endl;
			}

			sem_wait(&rwsem); //等待信号量由子线程处理完登录的响应消息后，通知这里

			if (g_isLoginSuccess) {
				//进入聊天主菜单页面
				isMainMenuRunning = true;
				mainMenu(clientfd);
			}

		}

		break;
		case 2: { //注册业务
			char name[50] = {0};
			char pwd[50] = {0};
			cout << "username:";
			cin.getline(name, 50);
			cout << "userpassword:";
			cin.getline(pwd, 50);

			json js;
			js["msgid"] = REG_MSG;
			js["name"] = name;
			js["password"] = pwd;
			string request = js.dump();

			int len = send(clientfd, request.c_str(), strlen(request.c_str()) + 1, 0);
			if (len == -1) {
				cerr << "send reg msg error:" << request << endl;
			}
			sem_wait(&rwsem); //等待信号量，子线程处理完注册消息会通知
		} break;
		case 3:
			close(clientfd);
			sem_destroy(&rwsem);
			exit(0);
		default:
			cerr << "invalid input!" << endl;
			break;
		}
	}
	return 0;
}
//处理登录的响应逻辑
void doLoginResponse(json &responsejs) {
	if (0 != responsejs["errno"].get<int>()) { //登陆失败
		cerr << responsejs["errmsg"] << endl;
		g_isLoginSuccess = false;
	} else { //登录成功
		//记录当前用户的id和name
		g_currentUser.setId(responsejs["id"].get<int>());
		g_currentUser.setName(responsejs["name"]);

		//记录当前用户的好友列表信息
		if (responsejs.contains("friends")) {
			//初始化
			g_currentUserFriendList.clear();

			vector<string> vec = responsejs["friends"];
			for (string &str : vec) {
				json js = json::parse(str);
				User user;
				user.setId(js["id"].get<int>());
				user.setName(js["name"]);
				user.setState(js["state"]);
				g_currentUserFriendList.emplace_back(user);
			}
		}
		//记录当前用户的群组列表信息
		if (responsejs.contains("groups")) {
			//初始化
			g_currentUserGroupList.clear();

			vector<string> vec1 = responsejs["groups"];
			for (string &groupstr : vec1) {
				json grpjs = json::parse(groupstr);
				Group group;
				group.setId(grpjs["id"].get<int>());
				group.setName(grpjs["groupname"]);
				group.setDesc(grpjs["groupdesc"]);

				vector<string> vec2 = grpjs["users"];
				// cout << "群组 " << group.getId() << " 的成员字符串数量：" << vec2.size()
				//<< endl; // 新增打印
				for (string &userstr : vec2) {
					GroupUser user;
					json js = json::parse(userstr);
					user.setId(js["id"].get<int>());
					user.setName(js["name"]);
					user.setRole(js["role"]);
					group.getUsers().emplace_back(user);
				}
				g_currentUserGroupList.emplace_back(group);
			}
		}

		//显示登录用户的基本信息
		showCurrentUserData();

		//显示当前用户的离线消息 个人聊天消息或群消息
		if (responsejs.contains("offlinemsg")) {
			vector<string> vec = responsejs["offlinemsg"];
			for (string &str : vec) {
				json js = json::parse(str);
				if (ONE_CHAT_MSG == js["msgid"].get<int>()) {
					cout << js["time"].get<string>() << " [" << js["id"] << "]" << js["name"].get<string>()
						 << " said: " << js["msg"].get<string>() << endl;
				} else {
					cout << "群消息[" << js["groupid"] << "]:" << js["time"].get<string>() << " [" << js["id"] << "]"
						 << js["name"].get<string>() << " said: " << js["msg"].get<string>() << endl;
				}
			}
		}
		g_isLoginSuccess = true;
	}
}

//处理注册的响应逻辑
void doRegResponse(json &responsejs) {

	if (0 != responsejs["errno"].get<int>()) { //注册失败
		cerr << "is already exist, register error!" << endl;
	} else { //注册成功
		cout << "register success,userid is " << responsejs["id"] << ",do not forger it!" << endl;
	}
}

// 子线程 接收线程
void readTaskHandler(int clientfd) {
	while (true) {
		char buffer[1024] = {0};
		int len = recv(clientfd, buffer, 1024, 0);
		if (-1 == len || 0 == len) {
			close(clientfd);
			exit(-1);
		}

		//接收ChatServer转发的数据，反序列化生成json数据对象
		json js = json::parse(buffer);
		int msgtype = js["msgid"].get<int>();
		if (ONE_CHAT_MSG == msgtype) {
			cout << js["time"].get<string>() << " [" << js["id"] << "]" << js["name"].get<string>()
				 << " said: " << js["msg"].get<string>() << endl;
			continue;
		}
		if (GROUP_CHAT_MSG == msgtype) {
			cout << "群消息[" << js["groupid"] << "]:" << js["time"].get<string>() << " [" << js["id"] << "]"
				 << js["name"].get<string>() << " said: " << js["msg"].get<string>() << endl;
			continue;
		}

		if (LOGIN_MSG_ACK == msgtype) {
			doLoginResponse(js); //处理登录响应的业务逻辑
			sem_post(&rwsem);	 //通知主线程，登录结果处理完成
			continue;
		}

		if (REG_MSG_ACK == msgtype) {
			doRegResponse(js);
			sem_post(&rwsem);
			continue;
		}
	}
}

//显示当前登录成功用户的基本信息
void showCurrentUserData() {
	cout << "====================login user====================" << endl;
	cout << "current login user => id:" << g_currentUser.getId() << " name:" << g_currentUser.getName() << endl;
	cout << "----------------------friend list----------------------" << endl;
	if (!g_currentUserFriendList.empty()) {
		for (User &user : g_currentUserFriendList) {
			cout << user.getId() << " " << user.getName() << " " << user.getState() << endl;
		}
	}
	cout << "----------------------group list----------------------" << endl;
	if (!g_currentUserGroupList.empty()) {
		for (Group &group : g_currentUserGroupList) {
			cout << group.getId() << " " << group.getName() << " " << group.getDesc() << endl;
			for (GroupUser &user : group.getUsers()) {
				cout << user.getId() << " " << user.getName() << " " << user.getState() << " " << user.getRole()
					 << endl;
			}
		}
	}
	cout << "=======================================================" << endl;
}

void help(int fd = 0, string str = "");

void chat(int, string);

void addfriend(int, string);

void creategroup(int, string);

void addgroup(int, string);

void groupchat(int, string);

void loginout(int, string);

//系统支持的客户端命令列表
unordered_map<string, string> commanMap = {{"help", "显示所有支持的命令格式，help"},
										   {"chat", "一对一聊天，格式chat:friendid:message"},
										   {"addfriend", "添加好友，格式addfriend:friendid"},
										   {"creategroup", "创建群组，格式creategroup:groupname:groupdesc"},
										   {"addgroup", "加入群组，格式addgroup:groupid"},
										   {"groupchat", "群聊，格式groupchat:groupid:message"},
										   {"loginout", "loginout"}};

//注册系统支持的客户端命令处理
unordered_map<string, function<void(int, string)>> commandHandlerMap = {
	{"help", help},			{"chat", chat},			  {"addfriend", addfriend}, {"creategroup", creategroup},
	{"addgroup", addgroup}, {"groupchat", groupchat}, {"loginout", loginout}};

//主聊天页面
void mainMenu(int clientfd) {
	help();

	char buffer[1024] = {0};
	while (isMainMenuRunning) {
		cin.getline(buffer, 1024);
		string commandbuf(buffer);
		string command; // 存储命令
		int idx = commandbuf.find(":");
		if (-1 == idx) {
			command = commandbuf;
		} else {
			command = commandbuf.substr(0, idx);
		}

		auto it = commandHandlerMap.find(command);
		if (it == commandHandlerMap.end()) {
			cerr << "invalid input command!" << endl;
			continue;
		}

		//调用相应命令的事件处理回调，mainMenu对修改封闭，添加新功能不需要修改原函数
		it->second(clientfd, commandbuf.substr(idx + 1, commandbuf.size() - idx));
		//调用命令处理方法
	}
}

void help(int, string) {
	cout << "show command list >>> " << endl;
	for (auto &p : commanMap) {
		cout << p.first << " : " << p.second << endl;
	}
	cout << endl;
}

void addfriend(int clientfd, string str) {
	int friendid = atoi(str.c_str());
	json js;
	js["msgid"] = ADD_FRIEND_MSG;
	js["id"] = g_currentUser.getId();
	js["friendid"] = friendid;
	string buffer = js.dump();

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send addfriend msg error -> " << buffer << endl;
	}
}

void chat(int clientfd, string str) {
	int idx = str.find(":"); // friendid:message
	if (-1 == idx) {
		cerr << "chat comman invalid!" << endl;
		return;
	}

	int friendid = atoi(str.substr(0, idx).c_str());
	string messages = str.substr(idx + 1, str.size() - idx);

	json js;
	js["msgid"] = ONE_CHAT_MSG;
	js["id"] = g_currentUser.getId();
	js["name"] = g_currentUser.getName();
	js["toid"] = friendid;
	js["msg"] = messages;
	js["time"] = getCurrentTime();
	string buffer = js.dump();

	// std::cout << "构建的JSON消息：" << js.dump(2) << std::endl;

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send chat msg error -> " << buffer << endl;
	}
}

void creategroup(int clientfd, string str) {
	int idx = str.find(":");
	if (-1 == idx) {
		cerr << "creategroup command invalid!" << endl;
		return;
	}

	string groupname = str.substr(0, idx);
	string groupdesc = str.substr(idx + 1, str.size() - idx);

	json js;
	js["msgid"] = CREATE_GROUP_MSG;
	js["id"] = g_currentUser.getId();
	js["groupname"] = groupname;
	js["groupdesc"] = groupdesc;
	string buffer = js.dump();

	// std::cout << "构建的JSON消息：" << js.dump(2) << std::endl;

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send creategroup msg error -> " << buffer << endl;
	}
}

void addgroup(int clientfd, string str) {
	int groupid = atoi(str.c_str());
	json js;
	js["msgid"] = ADD_GROUP_MSG;
	js["id"] = g_currentUser.getId();
	js["groupid"] = groupid;
	string buffer = js.dump();

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send addgroup msg error -> " << buffer << endl;
	}
}

void groupchat(int clientfd, string str) {
	int idx = str.find(":"); // friendid:message
	if (-1 == idx) {
		cerr << "groupchat comman invalid!" << endl;
		return;
	}

	int groupid = atoi(str.substr(0, idx).c_str());
	string messages = str.substr(idx + 1, str.size() - idx);

	json js;
	js["msgid"] = GROUP_CHAT_MSG;
	js["id"] = g_currentUser.getId();
	js["name"] = g_currentUser.getName();
	js["groupid"] = groupid;
	js["msg"] = messages;
	js["time"] = getCurrentTime();
	string buffer = js.dump();

	// std::cout << "构建的JSON消息：" << js.dump(2) << std::endl;

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send chat msg error -> " << buffer << endl;
	}
}

void loginout(int clientfd, string str) {
	json js;
	js["msgid"] = LOGIN_OUT_MSG;
	js["id"] = g_currentUser.getId();
	string buffer = js.dump();

	int len = send(clientfd, buffer.c_str(), strlen(buffer.c_str()) + 1, 0);
	if (-1 == len) {
		cerr << "send loginout msg error ->" << buffer << endl;
	} else {
		isMainMenuRunning = false;
	}
}

string getCurrentTime() {
	time_t now = time(nullptr);
	if (now == -1) {
		return "获取时间失败";
	}

	tm local_time = {0};
	if (localtime_r(&now, &local_time) == nullptr) {
		return "转换时间失败";
	}

	char time_buf[64] = {0};
	strftime(time_buf, sizeof(time_buf), "%Y-%m-%d %H:%M:%S", &local_time);
	return string(time_buf);
}