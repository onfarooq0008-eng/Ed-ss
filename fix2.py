import json, secrets
files = {p: open(p).read() for p in ('agent.js', 'bot.js', 'admin.js')}
def sub(p, old, new):
    assert files[p].count(old) == 1, p + ': not found: ' + old
    files[p] = files[p].replace(old, new)

if 'run_command' in files['agent.js']:
    raise SystemExit('Already applied')

sub('agent.js', "export async function agent(history, owner, download) {", r"""const SYS = [
  fn('run_command', 'Run a bash command on this Linux VPS', { command: str }),
  fn('read_file', 'Read a text file', { path: str }),
  fn('write_file', 'Create or overwrite a file', { path: str, content: str }),
  fn('send_file', 'Send a file from the VPS to the owner on WhatsApp', { path: str })
]
async function system_tool(name, a, sys) {
  const shown = name === 'run_command' ? a.command : name === 'write_file' ? `${a.path}\n${a.content}` : a.path
  if (!(await sys.approve(`${name}:\n${shown}`))) return 'The owner refused this action'
  if (name === 'run_command') {
    const r = await run('bash', ['-c', a.command], { cwd: '/root', timeout: 120000, maxBuffer: 5e6 })
      .catch(e => e)
    return `exit ${r.code ?? 0}\n${r.stdout || ''}\n${r.stderr || ''}`.slice(-5000)
  }
  if (name === 'read_file') return readFileSync(a.path, 'utf8')
  if (name === 'write_file') { writeFileSync(a.path, a.content); return 'Saved ' + a.path }
  await sys.sendFile(a.path)
  return 'Sent'
}

export async function agent(history, owner, download, sys) {""")
sub('agent.js', "  const routes = new Map()\n", "  if (sys) tools.push(...SYS)\n  const routes = new Map()\n")
sub('agent.js', "...cfg.skills.map(", "...(sys ? ['You are a coding and server agent for the owner. Use your tools to do the task step by step and check results.'] : []),\n    ...cfg.skills.map(")
sub('agent.js', "step < 6", "step < (sys ? 25 : 6)")
sub('agent.js', "        else if (route)", "        else if (sys && SYS.some(t => t.function.name === call.function.name)) result = await system_tool(call.function.name, args, sys)\n        else if (route)")

# approval prompts, only for the "Message yourself" chat
sub('bot.js', "async function reply(sock, jid, text, owner) {", r"""let pending, auto = false, mine = Promise.resolve()
const tools = (sock, jid) => ({
  approve: async what => {
    if (auto) return true
    await send(sock, jid, { text: `🔐 ${what.slice(0, 3000)}\n\nReply yes or no` })
    return new Promise(done => {
      const timer = setTimeout(() => { pending = null; done(false) }, 300000)
      pending = ok => { clearTimeout(timer); pending = null; done(ok) }
    })
  },
  sendFile: path => send(sock, jid, { document: { url: path }, fileName: path.split('/').pop(), mimetype: 'application/octet-stream' })
})

async function reply(sock, jid, text, owner, full) {""")
sub('bot.js', "await agent(messages, owner, fetcher)", "await agent(messages, owner, fetcher, full ? tools(sock, jid) : undefined)")
a = files['bot.js'].index('        if (me.includes(')
b = files['bot.js'].index("        if (text === '!off')")
files['bot.js'] = files['bot.js'][:a] + r"""        if (me.includes(jidNormalizedUser(jid))) {
          if (pending) { pending(/^(yes|y|ok|haan|han)$/i.test(text)); continue }
          if (/^!auto (on|off)$/.test(text)) {
            auto = text.endsWith('on')
            send(sock, jid, { text: 'Auto approve: ' + (auto ? 'ON' : 'OFF') }).catch(e => console.error(e.message))
            continue
          }
          mine = mine.then(async () => {
            const said = text || (msg.audioMessage ? await transcribe(m) : '')
            if (said) await reply(sock, jid, said, true, true)
          }).catch(e => {
            console.error(e.message)
            return send(sock, jid, { text: '❌ ' + e.message.slice(0, 300) }).catch(() => {})
          })
          continue
        }
""" + files['bot.js'][b:]

# song: if YouTube blocks the VPS, try SoundCloud
old = files['bot.js']
i = old.index("      await run('yt-dlp', [")
j = old.index("    }\n    const name = (await readdir(dir))")
block = old[i:j].replace("      await run('yt-dlp', [", "      const get = s => run('yt-dlp', [").replace("'--', src]", "'--', s]")
files['bot.js'] = old[:i] + block + """      await get(src).catch(e => {
        if (kind !== 'song' || target.startsWith('http')) throw e
        return get('scsearch1:' + target)
      })
""" + old[j:]

# stop printing the password in logs, and change it
sub('admin.js', "  user: admin  password: ' + cfg.password))", "  user: admin (password is in config.json)'))")
for p, s in files.items():
    open(p, 'w').write(s)
c = json.load(open('config.json'))
c['password'] = secrets.token_urlsafe(9)
json.dump(c, open('config.json', 'w'), indent=2)
print('Done. New panel password:', c['password'])
