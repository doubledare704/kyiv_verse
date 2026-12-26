import './style.css';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import RAPIER from '@dimforge/rapier3d-compat';

interface DynamicEntity {
  mesh: THREE.Mesh;
  body: RAPIER.RigidBody;
}

async function init(): Promise<void> {
  await RAPIER.init();

  // Renderer
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  document.body.appendChild(renderer.domElement);

  // Scene
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#0f172a');
  scene.fog = new THREE.Fog('#0f172a', 18, 48);

  // Camera
  const camera = new THREE.PerspectiveCamera(
    50,
    window.innerWidth / window.innerHeight,
    0.1,
    100,
  );
  camera.position.set(7, 6, 10);

  // Controls
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.05;
  controls.target.set(0, 1.5, 0);
  controls.maxPolarAngle = Math.PI / 2 - 0.02;

  // Lights
  const hemiLight = new THREE.HemisphereLight('#bae6fd', '#1e293b', 0.9);
  scene.add(hemiLight);

  const dirLight = new THREE.DirectionalLight('#ffffff', 2.2);
  dirLight.position.set(8, 14, 6);
  dirLight.castShadow = true;
  dirLight.shadow.mapSize.set(2048, 2048);
  dirLight.shadow.camera.near = 1;
  dirLight.shadow.camera.far = 40;
  const shadowBounds = 12;
  dirLight.shadow.camera.left = -shadowBounds;
  dirLight.shadow.camera.right = shadowBounds;
  dirLight.shadow.camera.top = shadowBounds;
  dirLight.shadow.camera.bottom = -shadowBounds;
  dirLight.shadow.bias = -0.0005;
  scene.add(dirLight);

  // Physics world
  const gravity = { x: 0.0, y: -9.81, z: 0.0 };
  const world = new RAPIER.World(gravity);

  // Ground
  const groundSize = 30;
  const groundThickness = 0.2;
  const groundMesh = new THREE.Mesh(
    new THREE.BoxGeometry(groundSize, groundThickness, groundSize),
    new THREE.MeshStandardMaterial({
      color: '#1e293b',
      roughness: 0.85,
      metalness: 0.1,
    }),
  );
  groundMesh.position.y = -groundThickness / 2;
  groundMesh.receiveShadow = true;
  scene.add(groundMesh);

  const gridHelper = new THREE.GridHelper(groundSize, 30, '#334155', '#253147');
  gridHelper.position.y = 0.005;
  scene.add(gridHelper);

  const groundBody = world.createRigidBody(
    RAPIER.RigidBodyDesc.fixed().setTranslation(0, -groundThickness / 2, 0),
  );
  world.createCollider(
    RAPIER.ColliderDesc.cuboid(groundSize / 2, groundThickness / 2, groundSize / 2).setFriction(
      0.8,
    ),
    groundBody,
  );

  // Dynamic entities
  const entities: DynamicEntity[] = [];
  const palette = ['#38bdf8', '#facc15', '#34d399', '#f472b6', '#fb923c', '#a78bfa'];
  const boxGeo = new THREE.BoxGeometry(1, 1, 1);
  const sphereGeo = new THREE.SphereGeometry(0.55, 32, 32);

  function spawnBox(x: number, y: number, z: number, color: string): void {
    const mat = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.35,
      metalness: 0.15,
    });
    const mesh = new THREE.Mesh(boxGeo, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    scene.add(mesh);

    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(x, y, z),
    );
    world.createCollider(
      RAPIER.ColliderDesc.cuboid(0.5, 0.5, 0.5).setRestitution(0.25).setFriction(0.6),
      body,
    );

    entities.push({ mesh, body });
  }

  function spawnSphere(x: number, y: number, z: number, color: string): void {
    const mat = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.2,
      metalness: 0.35,
    });
    const mesh = new THREE.Mesh(sphereGeo, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    scene.add(mesh);

    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(x, y, z),
    );
    world.createCollider(
      RAPIER.ColliderDesc.ball(0.55).setRestitution(0.65).setFriction(0.4),
      body,
    );

    entities.push({ mesh, body });
  }

  function resetScene(): void {
    for (const entity of entities) {
      scene.remove(entity.mesh);
      (entity.mesh.material as THREE.Material).dispose();
      world.removeRigidBody(entity.body);
    }
    entities.length = 0;

    // Create a small tower of boxes
    for (let y = 0; y < 4; y++) {
      for (let x = -1; x <= 1; x++) {
        const color = palette[(x + 1 + y) % palette.length];
        spawnBox(x * 1.05, 0.5 + y * 1.02, 0, color);
      }
    }

    // Drop a sphere above the stack
    spawnSphere(0.15, 7.5, 0.1, '#facc15');
  }

  resetScene();

  // Keyboard shortcuts
  window.addEventListener('keydown', (event) => {
    if (event.code === 'Space') {
      event.preventDefault();
      const x = (Math.random() - 0.5) * 4;
      const z = (Math.random() - 0.5) * 4;
      const color = palette[Math.floor(Math.random() * palette.length)];
      if (Math.random() > 0.5) {
        spawnBox(x, 8, z, color);
      } else {
        spawnSphere(x, 8, z, color);
      }
    } else if (event.code === 'KeyR') {
      resetScene();
    }
  });

  // Resize handler
  window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  });

  // Fixed-timestep animation loop
  const fixedDt = 1 / 60;
  let accumulator = 0;
  let lastTime = performance.now();

  function animate(now: number): void {
    requestAnimationFrame(animate);

    const delta = Math.min((now - lastTime) / 1000, 0.1);
    lastTime = now;
    accumulator += delta;

    while (accumulator >= fixedDt) {
      world.timestep = fixedDt;
      world.step();
      accumulator -= fixedDt;
    }

    for (const { mesh, body } of entities) {
      const t = body.translation();
      const r = body.rotation();
      mesh.position.set(t.x, t.y, t.z);
      mesh.quaternion.set(r.x, r.y, r.z, r.w);
    }

    controls.update();
    renderer.render(scene, camera);
  }

  requestAnimationFrame(animate);
}

void init();
