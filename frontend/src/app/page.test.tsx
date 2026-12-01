/**
 * Tests for Home page component.
 */

import { render, screen } from '@testing-library/react';
import Home from './page';

describe('Home', () => {
  it('renders the heading', () => {
    render(<Home />);
    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading).toBeInTheDocument();
    expect(heading).toHaveTextContent('Rahbar');
  });

  it('renders the description', () => {
    render(<Home />);
    const description = screen.getByText('Pakistani investor assistant');
    expect(description).toBeInTheDocument();
  });

  it('has accessible main landmark', () => {
    render(<Home />);
    const main = screen.getByRole('main');
    expect(main).toBeInTheDocument();
  });
});
