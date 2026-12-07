-- usage: set SHOTS = {{name, x,y,z, dx,dy,dz}, ...} before
local function look(x,y,z,dx,dy,dz)
  commands.setFreeCamera()
  local q = quatFromDir(vec3(dx,dy,dz))
  core_camera.setPosRot(0, x,y,z, q.x,q.y,q.z,q.w)
end
