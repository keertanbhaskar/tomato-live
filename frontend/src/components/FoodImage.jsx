import { useEffect, useState } from "react";
import { Utensils } from "lucide-react";

export default function FoodImage({ alt, src, className = "" }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => setFailed(false), [src]);

  if (src && !failed) {
    return <img alt={alt} className={className} loading="lazy" onError={() => setFailed(true)} src={src} />;
  }

  return (
    <div aria-label={`${alt} photo not provided`} className={`grid place-items-center bg-[#f7e6d8] text-[#e74735] ${className}`} role="img">
      <Utensils aria-hidden="true" size={25} />
    </div>
  );
}
