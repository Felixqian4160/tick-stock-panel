import { lazy } from 'react'
import type { FrontendExtension } from '@/extensions/types'
import { IconFactors } from '@/components/BrandIcons'

export const FactorMatrix = lazy(() => import('./Page').then(m => ({ default: m.FactorMatrix })))

const extension: FrontendExtension = {
  id: 'official.factor-matrix',
  apiVersion: 1,
  routes: [
    { id: 'factor-matrix', path: '/factor-matrix', component: FactorMatrix },
  ],
  navigation: [
    { id: 'factor-matrix', routeId: 'factor-matrix', label: '因子矩阵', icon: IconFactors },
  ],
}

export default extension