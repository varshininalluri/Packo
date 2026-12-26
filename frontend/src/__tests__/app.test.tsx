import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { LandingPage } from '../pages/LandingPage'
import { LoginPage } from '../pages/LoginPage'
import { formatBytes, formatLevel } from '../utils/format'

describe('PackSense AI Frontend Smoke Tests', () => {
  it('renders LandingPage headline and key CTAs', () => {
    render(
      <AuthProvider>
        <BrowserRouter>
          <LandingPage />
        </BrowserRouter>
      </AuthProvider>
    )
    expect(screen.getByText(/Intelligent/i)).toBeInTheDocument()
    expect(screen.getByText(/Start Free Analysis/i)).toBeInTheDocument()
    expect(screen.getByText(/Modified Atmosphere Packaging/i)).toBeInTheDocument()
  })

  it('renders LoginPage with form fields and demo credentials', () => {
    render(
      <AuthProvider>
        <BrowserRouter>
          <LoginPage />
        </BrowserRouter>
      </AuthProvider>
    )
    expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument()
    expect(screen.getByText(/researcher@packsense\.ai/i)).toBeInTheDocument()
  })

  it('formats engineering levels and file sizes cleanly', () => {
    expect(formatLevel('very_high')).toBe('Very High')
    expect(formatBytes(2048)).toBe('2.0 KB')
  })
})
