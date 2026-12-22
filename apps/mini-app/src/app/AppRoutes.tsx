import { Route, Routes } from 'react-router-dom'

import { RequireSession } from '../auth/RequireSession'
import { AppLayout } from '../layouts/AppLayout'
import { DeveloperAccess } from '../components/developer/DeveloperAccess'
import { AppointmentDetailPage } from '../pages/AppointmentDetailPage'
import { AppointmentsPage } from '../pages/AppointmentsPage'
import { BookingPage } from '../pages/BookingPage'
import { ContactsPage } from '../pages/ContactsPage'
import { HomePage } from '../pages/HomePage'
import { MasterProfilePage } from '../pages/MasterProfilePage'
import { MastersPage } from '../pages/MastersPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { NotificationsPage } from '../pages/NotificationsPage'
import { ProfilePage } from '../pages/ProfilePage'
import { PromosPage } from '../pages/PromosPage'
import { ReschedulePage } from '../pages/ReschedulePage'
import { ServicesPage } from '../pages/ServicesPage'
import { DeveloperBusinessPage } from '../pages/developer/DeveloperBusinessPage'
import { DeveloperDashboardPage } from '../pages/developer/DeveloperDashboardPage'

export function AppRoutes() {
  return (
    <Routes>
      <Route
        element={
          <RequireSession>
            <AppLayout />
          </RequireSession>
        }
      >
        <Route index element={<HomePage />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="masters" element={<MastersPage />} />
        <Route path="masters/:masterId" element={<MasterProfilePage />} />
        <Route path="booking" element={<BookingPage />} />
        <Route path="appointments" element={<AppointmentsPage />} />
        <Route path="appointments/:id" element={<AppointmentDetailPage />} />
        <Route path="appointments/:id/reschedule" element={<ReschedulePage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="contacts" element={<ContactsPage />} />
        <Route path="promos" element={<PromosPage />} />
        <Route path="developer" element={<DeveloperAccess />}>
          <Route index element={<DeveloperDashboardPage />} />
          <Route path="businesses/:businessId" element={<DeveloperBusinessPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
