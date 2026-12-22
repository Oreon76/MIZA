import promoCertificate from '../assets/promo-certificate.jpg'
import promoFamily from '../assets/promo-family.jpg'
import { PageHeader } from '../components/ui/PageHeader'

const promos = [
  {
    src: promoFamily,
    alt: 'Акция «Отец+Сын» — скидка в барбершопе МИЗА',
  },
  {
    src: promoCertificate,
    alt: 'Подарочный сертификат барбершопа МИЗА',
  },
]

export function PromosPage() {
  return (
    <div className="screen page-enter">
      <PageHeader title="Акции" back />

      <div className="space-y-4">
        {promos.map((promo) => (
          <figure
            key={promo.alt}
            className="overflow-hidden rounded-card border border-line bg-elevated p-1.5"
          >
            <img src={promo.src} alt={promo.alt} className="block w-full rounded-[10px]" />
          </figure>
        ))}
      </div>
    </div>
  )
}
