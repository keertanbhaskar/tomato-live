import { Canvas } from "@react-three/fiber";

function RiderMarker({ rider }) {
  if (rider.latitude == null || rider.longitude == null) return null;
  const x = (rider.longitude - 77.5946) * 900;
  const z = (rider.latitude - 12.9716) * 900;
  return (
    <mesh position={[x, 0.35, z]}>
      <coneGeometry args={[0.18, 0.7, 12]} />
      <meshStandardMaterial color={rider.is_online ? "#e39b58" : "#93a0b8"} />
    </mesh>
  );
}

export default function CityView({ riders }) {
  return (
    <div className="h-72 overflow-hidden border border-line bg-ink" aria-label="Actual rider locations in Bengaluru">
      <Canvas camera={{ position: [0, 8, 10], fov: 50 }}>
        <ambientLight intensity={1.4} />
        <directionalLight position={[5, 8, 5]} intensity={1.2} />
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
          <planeGeometry args={[16, 16]} />
          <meshStandardMaterial color="#121a2b" />
        </mesh>
        {(riders || []).map((rider) => <RiderMarker key={rider.id} rider={rider} />)}
      </Canvas>
    </div>
  );
}
