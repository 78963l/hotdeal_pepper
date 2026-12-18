from . import manual, sharelink
api = sharelink.OpenAPI()
tid, name = manual.resolve("https://toss.shopping/_m/PPpT2v8")
print("tacaId", tid, "name", name)
print("link", api.issue_link_taca(tid))
