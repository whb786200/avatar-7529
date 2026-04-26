import requests

app_id = "cli_a94103a2d2b8dbb4"
app_secret = "ztG0yFf7hRpXP7YHMck3gbpD1zGNRJ65"

resp = requests.post(
    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
    json={"app_id": app_id, "app_secret": app_secret},
    timeout=10
)
data = resp.json()
print(f"code: {data.get('code')}")
print(f"msg: {data.get('msg')}")
if data.get("tenant_access_token"):
    print(f"token获取成功，长度: {len(data['tenant_access_token'])}")
else:
    print(f"token获取失败: {data}")
