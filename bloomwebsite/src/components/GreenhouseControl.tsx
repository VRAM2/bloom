import { IconBack } from "./icons";
import "./GreenhouseControl.css";

type GreenhouseControlProps = { plantId?: number; onBack: () => void };

export default function GreenhouseControl({ onBack }: GreenhouseControlProps) {
  return (
    <section className="gc">
      <header className="gc__header">
        <button className="gc__back glass" type="button" onClick={onBack} aria-label="Назад">
          <IconBack size={22} />
        </button>
        <div className="gc__heading">
          <h1 className="gc__title">Управление</h1>
        </div>
      </header>
      <p className="gc__empty">Раздел в разработке</p>
    </section>
  );
}
