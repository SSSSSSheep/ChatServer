#include <json.hpp>

using json = nlohmann::json;
#include <iostream>
#include <map>
#include <string>
#include <vector>

using namespace std;

// json 序列化 示例1
string func1() {
	json js;

	js["msg_type"] = 2;
	js["from"] = "zhangsan";
	js["to"] = "lisi";
	js["msg"] = "hello,tell me what's going on ringht now!";

	string sendBuf = js.dump();
	return sendBuf;
}

// json 序列化 示例2
string func2() {
	json js;

	js["id"] = {1, 2, 3, 4, 5};

	js["msg"]["zhang san"] = "hello world";
	js["msg"]["jubaobao"] = "hello china";
	js["msg"] = {{"zhang san", "hello world"}, {"jubaobao", "hello china"}};

	string sendBuf = js.dump();
	return sendBuf;
}

// json 序列化 示例3
string func3() {
	json js;

	vector<int> vec;
	vec.push_back(1);
	vec.push_back(2);
	vec.push_back(3);

	js["list"] = vec;

	map<int, string> m;
	m.insert({1, "泰山"});
	m.insert({2, "华山"});
	m.insert({3, "老君山"});

	js["path"] = m;

	string sendBuf = js.dump();
	return sendBuf;
}

int main() {

	string recvBuf = func1();
	//数据的反序列化 json字符串 -> 反序列化 数据对象 （看做容器，方便访问）
	json jsbuf = json::parse(recvBuf);
	cout << jsbuf["msg_type"] << endl;
	cout << jsbuf["from"] << endl;
	cout << jsbuf["to"] << endl;
	cout << jsbuf["msg"] << endl;

	cout << "-----------------" << endl;

	string recvBuf2 = func2();
	json jsbuf2 = json::parse(recvBuf2);
	cout << jsbuf2["id"] << endl;

	auto arr = jsbuf2["id"];
	cout << arr[2] << endl;

	auto jsmsg = jsbuf2["msg"];
	cout << jsmsg["jubaobao"] << endl;

	cout << "-----------------" << endl;

	string recvBuf3 = func3();
	json jsbuf3 = json::parse(recvBuf3);
	// js对象里面的数组类型，直接放入vector容器当中
	vector<int> vec = jsbuf3["list"];
	for (auto& i : vec)
		cout << i << " ";
	cout << endl;
	map<int, string> m = jsbuf3["path"];
	for (auto p : m)
		cout << p.first << " " << p.second << endl;
	cout << endl;
	return 0;
}