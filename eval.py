import os
import httpx
import asyncio
from dotenv import load_dotenv

from collections import Counter
from eval_set import EVAL_SET, HELD_OUT_SET

load_dotenv()
TIME_OUT = 30

def contains_all(test_string: str, key_word_list: list[str]) -> bool:
    if key_word_list:
        for item in key_word_list:
            if item not in test_string:
                return False
        return True
    else:
        raise ValueError("用户忘记填写关键词!")

def judge(question: dict, answer: str) -> bool:
    if question["type"] == "must_include":
        if contains_all(answer, question["keywords"]):
            return True
        return False

    elif question["type"] == "must_not_include":
        if [item for item in question["keywords"] if item in answer]:
            return False
        return True

    else:
        raise ValueError(f"{question['question']}这条问题的type类型写错了,错误信息:{question['type']}")

def validate_response(resp_data: dict) -> bool:
    if "answer" not in resp_data or "sources" not in resp_data:
        return False
    if not isinstance(resp_data["answer"], str):
        return False
    if not isinstance(resp_data["sources"], list):
        return False
    for s in resp_data["sources"]:
        if "chunk" not in s or "cosine" not in s:
            return False
        if not isinstance(s["chunk"], str):
            return False
        if not isinstance(s["cosine"], (int, float)):
            return False
    return True


async def get_answer(question: str) -> str:
    url = os.getenv("EVAL_API_URL", "http://127.0.0.1:8000/ask")
    async with httpx.AsyncClient(timeout=TIME_OUT) as client:
        resp = await client.post(url, json={"question": question})
        resp.raise_for_status()
        data = resp.json()
        return data

async def run_eval(eval_set: list[dict]):
    fail_dict = {}
    pass_dict = {}
    struct_err_dict = {}
    network_err_dict = {}
    client_err_dict = {}
    server_err_dict = {}
    total_right_number = 0

    for index in range(len(eval_set)):
        try:
            full_resp = await get_answer(eval_set[index]['question'])
            if not validate_response(full_resp):
                struct_err_dict[eval_set[index]["category"]] = struct_err_dict.get(eval_set[index]["category"], 0) + 1
                print(f"结构错误{eval_set[index]['question']}")
                continue
            answer = full_resp["answer"]
            if judge(eval_set[index], answer):
                print(f"[通过] {eval_set[index]['question']}")
                if eval_set[index]["category"] not in pass_dict:
                    pass_dict[eval_set[index]["category"]] = 1
                else:
                    pass_dict[eval_set[index]["category"]] += 1
                total_right_number += 1
            else:
                print(f"[不通过] {eval_set[index]['question']}")
                print(answer)
                if eval_set[index]["category"] not in fail_dict:
                    fail_dict[eval_set[index]["category"]] = 1
                else:
                    fail_dict[eval_set[index]["category"]] += 1

        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            if 400 <= code < 500:
                print(f"[4xx 客户端错误] {eval_set[index]['question']} code={code}")
                client_err_dict[eval_set[index]["category"]] = client_err_dict.get(eval_set[index]["category"], 0) + 1
            elif 500 <= code < 600:
                print(f"[5xx 服务端错误] {eval_set[index]['question']} code={code}")
                server_err_dict[eval_set[index]["category"]] = server_err_dict.get(eval_set[index]["category"], 0) + 1
        except httpx.TransportError as e:
            print(f"[网络传输异常] {eval_set[index]['question']}：{e}")
            network_err_dict[eval_set[index]["category"]] = network_err_dict.get(eval_set[index]["category"], 0) + 1
        except ValueError as e:
            print(f"题目出错了! {e}")

    total_dict = Counter(fail_dict) + Counter(pass_dict) + Counter(network_err_dict) + Counter(server_err_dict) + Counter(client_err_dict) + Counter(struct_err_dict)
    for key, value in sorted(total_dict.items(), reverse=True):
        struct_err_cnt = struct_err_dict.get(key, 0)
        network_err_cnt = network_err_dict.get(key, 0)
        client_err_cnt = client_err_dict.get(key, 0)
        server_err_cnt = server_err_dict.get(key, 0)
        print(f"{key} 通过{pass_dict.get(key, 0)}/{value}, 结构错误:{struct_err_cnt}, 网络错误:{network_err_cnt}, 客户端错误:{client_err_cnt}, 服务端错误:{server_err_cnt}")

    total_struct_err_cnt = sum(struct_err_dict.values())
    total_network_err_cnt = sum(network_err_dict.values())
    total_server_err_cnt = sum(server_err_dict.values())
    total_client_err_cnt = sum(client_err_dict.values())
    print(f"通过{total_right_number}/{len(eval_set)}, 结构错误总数:{total_struct_err_cnt}, 网络异常总数:{total_network_err_cnt}, 客户端错误总数:{total_client_err_cnt}, 服务端错误总数:{total_server_err_cnt}")

if __name__ == "__main__":
    asyncio.run(run_eval(EVAL_SET))