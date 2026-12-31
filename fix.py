import secrets, json
def patch(path, old, new):
    s = open(path).read()
    if new in s: return
    assert s.count(old) == 1, 'not found in ' + path
    open(path, 'w').write(s.replace(old, new))

# search: no crash on empty results, retry without quotes
patch('tools.py', "        print(json.dumps(DDGS().text(arg, max_results=5)))", """        out = []
        for q in (arg, arg.replace('"', '')):
            try:
                out = DDGS().text(q, max_results=5)
                break
            except Exception:
                pass
        print(json.dumps(out) if out else 'No results found')""")

# "song <name>" / "<name> video bhejo" goes straight to YouTube, without the model
patch('bot.js', "async function reply(sock, jid, text, owner) {\n", r"""async function reply(sock, jid, text, owner) {
  const ask = /\b(download|send|bhej\w*|sunao|chahiye)\b/gi
  const kind = /\b(song|gana|naat|audio|mp3|video)\b/i.exec(text)?.[1].toLowerCase()
  if (kind && !findVideoUrl(text) && text.length < 150 && (/^(song|gana|naat|video)\s/i.test(text) || text.search(ask) >= 0)) {
    const name = text.replace(ask, '').replace(/"/g, '').trim()
    return download(sock, jid, kind === 'video' ? 'video' : 'song', name)
  }
""")

# new panel password, because the old one was shared in a photo
c = json.load(open('config.json'))
c['password'] = secrets.token_urlsafe(9)
json.dump(c, open('config.json', 'w'), indent=2)
print('Fixed. New panel password:', c['password'])
