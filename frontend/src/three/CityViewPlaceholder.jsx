import { MapPin } from "lucide-react";

export default function CityViewPlaceholder({ riders }) {
  const activeRiders = riders.filter((rider) => rider.is_online).length;

  return (
    <div
      aria-label={`Rider status summary, ${activeRiders} riders online`}
      className="flex min-h-56 flex-col items-center justify-center gap-3 border border-line bg-ink px-5 py-8 text-center"
      role="img"
    >
      <MapPin aria-hidden="true" className="text-tomato" size={32} />
      <p className="font-medium text-white">Rider operations map</p>
      <p className="text-sm text-quiet">
        {activeRiders} {activeRiders === 1 ? "rider is" : "riders are"} currently online.
        Live coordinates are listed below.
      </p>
    </div>
  );
}
