from odoo import models, fields, api
from odoo.exceptions import ValidationError


class PropertyBuilding(models.Model):
    _name = 'property.building'
    _description = 'Property / Building'

    name = fields.Char(string='Property Name', required=True)
    address = fields.Text(string='Location / Address')
    property_type = fields.Selection([
        ('apartment', 'Apartment Block'),
        ('residential', 'Residential House / Estate'),
        ('commercial', 'Commercial Building'),
    ], string='Property Type', default='apartment', required=True)
    unit_ids = fields.One2many('property.unit', 'building_id', string='Rental Units')

    # Computed Summary Fields
    total_units = fields.Integer(string='Total Units', compute='_compute_building_metrics')
    available_units = fields.Integer(string='Available Units', compute='_compute_building_metrics')
    occupancy_rate = fields.Float(string='Occupancy Rate (%)', compute='_compute_building_metrics')
    total_monthly_revenue = fields.Float(string='Monthly Revenue', compute='_compute_building_metrics')

    @api.depends('unit_ids.status', 'unit_ids.monthly_rent')
    def _compute_building_metrics(self):
        for building in self:
            units = building.unit_ids
            total = len(units)
            occupied_units = units.filtered(lambda u: u.status == 'occupied')
            available = len(units.filtered(lambda u: u.status == 'available'))

            building.total_units = total
            building.available_units = available
            building.occupancy_rate = (len(occupied_units) / total * 100.0) if total > 0 else 0.0
            building.total_monthly_revenue = sum(occupied_units.mapped('monthly_rent'))


class PropertyUnit(models.Model):
    _name = 'property.unit'
    _description = 'Rental Unit / Apartment'

    name = fields.Char(string='Unit Number / Name', required=True)
    building_id = fields.Many2one('property.building', string='Building', required=True, ondelete='cascade')
    bedrooms = fields.Integer(string='Bedrooms', default=1)
    monthly_rent = fields.Float(string='Monthly Rent', required=True)
    status = fields.Selection([
        ('available', 'Available'),
        ('occupied', 'Occupied'),
        ('maintenance', 'Under Maintenance'),
    ], string='Status', default='available', required=True)
    tenant_id = fields.Many2one('res.partner', string='Current Tenant')
    lease_ids = fields.One2many('property.lease', 'unit_id', string='Lease History')

    @api.onchange('tenant_id')
    def _onchange_tenant_id(self):
        if self.tenant_id:
            if self.status != 'maintenance':
                self.status = 'occupied'
        elif self.status == 'occupied':
            self.status = 'available'

    @api.constrains('monthly_rent')
    def _check_monthly_rent(self):
        for unit in self:
            if unit.monthly_rent <= 0:
                raise ValidationError('Monthly rent must be greater than zero.')

    @api.constrains('status', 'tenant_id')
    def _check_maintenance_tenant(self):
        for unit in self:
            if unit.status == 'maintenance' and unit.tenant_id:
                raise ValidationError('You cannot assign a tenant to a unit that is Under Maintenance.')


class PropertyLease(models.Model):
    _name = 'property.lease'
    _description = 'Tenancy / Lease Agreement'

    name = fields.Char(string='Lease Reference', required=True, default='New Lease')
    unit_id = fields.Many2one('property.unit', string='Rental Unit', required=True, ondelete='restrict')
    building_id = fields.Many2one(
        'property.building',
        string='Building',
        related='unit_id.building_id',
        store=True,
        readonly=True,
    )
    tenant_id = fields.Many2one('res.partner', string='Tenant', required=True)
    start_date = fields.Date(string='Start Date', required=True, default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', required=True)
    monthly_rent = fields.Float(string='Monthly Rent', required=True)
    security_deposit = fields.Float(string='Security Deposit', default=0.0)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('terminated', 'Terminated'),
    ], string='Status', default='draft', required=True)

    @api.onchange('unit_id')
    def _onchange_unit_id(self):
        if self.unit_id:
            self.monthly_rent = self.unit_id.monthly_rent
            if self.name == 'New Lease':
                self.name = f"Lease - {self.unit_id.name}"

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for lease in self:
            if lease.start_date and lease.end_date and lease.end_date <= lease.start_date:
                raise ValidationError('Lease End Date must be after the Start Date.')

    @api.constrains('monthly_rent', 'security_deposit')
    def _check_amounts(self):
        for lease in self:
            if lease.monthly_rent <= 0:
                raise ValidationError('Lease monthly rent must be greater than zero.')
            if lease.security_deposit < 0:
                raise ValidationError('Security deposit cannot be negative.')

    def action_confirm(self):
        for lease in self:
            if lease.unit_id.status == 'maintenance':
                raise ValidationError('Cannot confirm lease: this unit is currently Under Maintenance.')
            existing_active = self.search([
                ('unit_id', '=', lease.unit_id.id),
                ('state', '=', 'active'),
                ('id', '!=', lease.id),
            ])
            if existing_active:
                raise ValidationError(f'Unit {lease.unit_id.name} already has an active lease ({existing_active[0].name}).')

            lease.state = 'active'
            lease.unit_id.write({
                'status': 'occupied',
                'tenant_id': lease.tenant_id.id,
            })

    def action_terminate(self):
        for lease in self:
            lease.state = 'terminated'
            if lease.unit_id.tenant_id == lease.tenant_id:
                lease.unit_id.write({
                    'status': 'available',
                    'tenant_id': False,
                })

    def action_expire(self):
        for lease in self:
            lease.state = 'expired'
            if lease.unit_id.tenant_id == lease.tenant_id:
                lease.unit_id.write({
                    'status': 'available',
                    'tenant_id': False,
                })

    def action_draft(self):
        for lease in self:
            lease.state = 'draft'
