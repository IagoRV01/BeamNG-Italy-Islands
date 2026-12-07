-- run with gcmd: takes one preview per island spawn (camera behind/above, looking along the spawn heading)
local names = {}
for _, n in ipairs(scenetree.findClassObjects('SpawnSphere')) do
  if n:find('^spawn_east') or n:find('^spawn_southeast') or n:find('^spawn_southwest') then names[#names+1] = n end
end
table.sort(names)
islandPreview = {list = names, i = 0, t = 0}
ui_visibility.setCef(false)
local v = getPlayerVehicle(0)
local function setup(n)
  local o = scenetree.findObject(n)
  local p = o:getPosition()
  local r = o:getRotation()            -- quat
  local fwd = r * vec3(0, 1, 0)
  fwd.z = 0; fwd:normalize()
  spawn.safeTeleport(v, p + vec3(0,0,0.5), quatFromDir(fwd))
  commands.setFreeCamera()
  local cam = p - fwd * 14 + vec3(0, 0, 6)
  local q = quatFromDir((p + fwd * 30) - cam)
  core_camera.setPosRot(0, cam.x, cam.y, cam.z, q.x, q.y, q.z, q.w)
end
local M = {}
function M.onUpdate(dt)
  local s = islandPreview
  if not s then return end
  s.t = s.t + dt
  if s.state == nil then s.i = 1; setup(s.list[1]); s.state = 'wait'; s.t = 0
  elseif s.state == 'wait' and s.t > 6 then
    islandShot('prev_' .. s.list[s.i]); s.state = 'shot'; s.t = 0
  elseif s.state == 'shot' and s.t > 2 then
    s.i = s.i + 1
    if s.i > #s.list then ui_visibility.setCef(true); writeFile('/previews_done.txt', 'ok'); islandPreview = nil; return end
    setup(s.list[s.i]); s.state = 'wait'; s.t = 0
  end
end
extensions.unload('islandpreview'); package.loaded['islandpreview'] = M
extensions.load('islandpreview')
print('previews for', #names)
