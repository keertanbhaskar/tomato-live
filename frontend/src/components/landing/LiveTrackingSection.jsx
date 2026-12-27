import { ArrowRight, Bike, Check, MapPin, PackageCheck } from "lucide-react";
import { Link } from "react-router-dom";

export default function LiveTrackingSection() {
  return (
    <section aria-labelledby="tracking-heading" className="tracking-section section-pad">
      <div className="tracking-copy">
        <p className="eyebrow eyebrow-light">A little more peace of mind</p>
        <h2 id="tracking-heading">Your Order. Your Rider. Every Moment.</h2>
        <p>
          Stay informed from restaurant preparation to your doorstep with real-time delivery updates.
        </p>
        <Link className="button button-light button-large" to="/register">
          Get started <ArrowRight aria-hidden="true" size={18} />
        </Link>
      </div>

      <div className="tracking-preview-wrap">
        <div aria-label="Illustrative preview of order progress, not live delivery data" className="tracking-preview">
          <div className="preview-header">
            <span className="preview-brand"><PackageCheck aria-hidden="true" size={18} /> Order progress</span>
            <span className="preview-label">Preview</span>
          </div>
          <div aria-hidden="true" className="preview-route">
            <span className="route-node route-node-start"><Check size={14} /></span>
            <span className="route-dash" />
            <span className="route-pin"><MapPin size={25} /></span>
            <span className="route-dash route-dash-short" />
            <span className="route-node route-node-end"><MapPin size={15} /></span>
            <span className="route-bike"><Bike size={21} /></span>
          </div>
          <ol className="preview-steps">
            <li className="preview-step is-complete">
              <span className="preview-step-marker"><Check aria-hidden="true" size={12} /></span>
              <span><strong>Order confirmed</strong><small>Your restaurant has your order</small></span>
            </li>
            <li className="preview-step is-current">
              <span className="preview-step-marker"><span /></span>
              <span><strong>Being prepared</strong><small>Updates follow each order milestone</small></span>
            </li>
            <li className="preview-step">
              <span className="preview-step-marker" />
              <span><strong>On the way</strong><small>Delivery progress appears when available</small></span>
            </li>
          </ol>
          <p className="preview-disclaimer">
            Illustrative preview. No live rider position or delivery is shown here.
          </p>
        </div>
        <span aria-hidden="true" className="tracking-spark tracking-spark-one">+</span>
        <span aria-hidden="true" className="tracking-spark tracking-spark-two">+</span>
      </div>
    </section>
  );
}
