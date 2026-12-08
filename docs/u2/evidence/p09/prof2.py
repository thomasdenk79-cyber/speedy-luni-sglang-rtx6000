import json,urllib.request,sys,time,threading,os
U='http://127.0.0.1:30000'; K=os.environ['FLASH_NEXT_ADMIN_API_KEY']
def post(p,b,auth=False):
    h={'Content-Type':'application/json'}
    if auth: h['Authorization']='Bearer '+K
    return urllib.request.urlopen(urllib.request.Request(U+p,data=json.dumps(b).encode(),headers=h),timeout=900).read()
body={"model":"qwen3.8-flash-next","messages":[{"role":"user","content":"Write a detailed 900-word essay about the history of the printing press."}],"max_tokens":1200,"temperature":0,"chat_template_kwargs":{"enable_thinking":False}}
post('/v1/chat/completions',body)
t=threading.Thread(target=post,args=('/v1/chat/completions',body)); t.start(); time.sleep(3)
print(post('/start_profile',{"output_dir":sys.argv[1],"num_steps":60,"activities":["GPU"]},True)); t.join()
